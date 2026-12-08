# Red Tower in lines, the lean version (Vittorio's note, Nov 24: "this model needs to be lean, so many artifacts; fix
# those axo models across the whole platform"). Same camera, frame and layout data as axo2.py; only the lines change:
# instead of every triangle edge, the drawing is the boundary between surfaces as seen. Each visible pixel takes a
# surface: the walls and cladding by their facing direction, a window or door (frame, its depth and the glass) as one surface,
# metal and the skylight by their object. Specks and strips thinner than a couple of pixels join their neighbours, so
# grooves, trims, mullions and frame depths disappear. A line runs where two surfaces meet or the depth jumps; each
# boundary is drawn once and straightened (Douglas-Peucker), so no doubled, broken or jittery strokes.
# Each line takes the zone of its nearer side (Home's five zones, axo2.zone_of). Dec 7: along a line the zone may not
# flicker (steady), so the seam where the east block's roof meets the tower is drawn; and a box-like metal part (the
# balcony's railing) also gets the lines between its own faces (box_creases), which one surface per object leaves out.
#   python -I axo3.py GLB OUT.json
import json, math, os, sys, time
import numpy as np
from scipy import ndimage as ndi
from skimage.measure import approximate_polygon

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
src = open(os.path.join(HERE, "axo2.py")).read()
src = src.replace('if __name__ == "__main__":', 'if False:')
src = src.replace("return dict(segs=segs, anchors=anc,", "return dict(_fid=fid, _zb=zb, _c=c, segs=segs, anchors=anc,")
A2 = {"__file__": os.path.join(HERE, "axo2.py"), "__name__": "axo2p"}
exec(compile(src, "axo2p", "exec"), A2)
load = A2["load"]; prepare = A2["prepare"]; view = A2["view"]; axes = A2["axes"]; band_of = A2["band_of"]; zone_of = A2["zone_of"]; PXCM = A2["PXCM"]

DEPTH_STEP = 12.0     # cm: same surface kind, but the depth jumps: a line (a façade set back, a parapet)
PROFILE = 40.0        # cm: a jump this big, or the sky behind, is a profile line (drawn stronger)
MIN_AREA = 36         # px: specks smaller than this join their neighbours
MIN_WIDTH = 2.6       # px: strips thinner than this (2 * area / perimeter) join their neighbours
TOL = 1.3             # px: straightening tolerance (a crack-edge staircase strays up to about 0.7 px)
MIN_LEN = 5.0         # px: shorter lines are dropped
MIN_RUN = 12          # px: along one line the zone can't flicker (see steady)
TOL_SEAM = 2.0        # px: straightening tolerance on those seams, where the z-buffer picks either surface at random
BOXY = 0.95           # share of a metal part's area facing an axis (within about 5 degrees) for it to count as a box
BOX_CREASE = 45.0     # degrees: a box's edge is a line where its two faces turn more than this


def face_labels(M):
    """A surface id per triangle: walls and cladding by facing direction; openings by facing direction; metal, skylight
    and watched objects by object."""
    keep, fobj, n = M["keep"], M["fobj"], M["n"]
    kind = np.zeros(len(keep), np.int64)          # 1 envelope, 2 opening, 3 metal, 4 skylight, 5 interior
    for oi, (name, mat, p, idx, w) in enumerate(keep):
        b = name[6:] if name.startswith("lvl") else name
        if w in ("window_guest_room", "door_balcony") or b.startswith(("glass", "garage_door")) or (b.startswith("frame") and mat in ("rt_frame", "rt_window_alu")):
            kind[oi] = 2
        elif b.startswith("metal"):
            kind[oi] = 3
        elif b.startswith("skylight"):
            kind[oi] = 4
        elif w:
            kind[oi] = 5
        else:
            kind[oi] = 1
    fk = kind[fobj]
    q = np.round(n * 3).astype(np.int64) + 3                   # facing direction, about 20 degree buckets
    nid = q[:, 0] * 49 + q[:, 1] * 7 + q[:, 2]
    # envelope by facing direction; a window or door (frame, its depth and the glass) as one surface; the rest by object
    lab = np.where(fk == 1, 1000 + nid, np.where(fk == 2, 2000, fk * 1000 + 500 + fobj))
    return lab


def boxy_parts(M, tri):
    """The connected parts (shared corners, within one object) of the triangles in tri, and for each triangle whether its
    part is a box: at least BOXY of its area facing an axis (the balcony's railing), not curved or sloped (a gutter)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    F, P, fobj, n = M["F"][tri], M["P"], M["fobj"][tri], M["n"][tri]
    q = np.round(P[F.ravel()] / 0.05).astype(np.int64)
    key = np.concatenate([np.repeat(fobj, 3)[:, None], q], 1)
    _, vid = np.unique(key, axis=0, return_inverse=True)
    vid = vid.ravel().reshape(-1, 3)
    nv = int(vid.max()) + 1
    r = np.concatenate([vid[:, 0], vid[:, 1], vid[:, 2]]); c = np.concatenate([vid[:, 1], vid[:, 2], vid[:, 0]])
    _, comp = connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(nv, nv)), directed=False)
    part = comp[vid[:, 0]]
    tp = P[F]; area = np.linalg.norm(np.cross(tp[:, 1] - tp[:, 0], tp[:, 2] - tp[:, 0]), axis=1) / 2
    axis = np.abs(n).max(1) > 0.996
    tot = np.bincount(part, area); ax = np.bincount(part, area * axis)
    return part, (ax / np.maximum(tot, 1e-9))[part] >= BOXY


def box_creases(M):
    """The balcony's railing is one metal object with the house's other metal, and metal is one surface per object, so
    the lines between its own faces (the front panel's top edge seen against its side panel, its outer corners) never
    showed (Vittorio, Dec 7). For every boxy metal part: its sharp edges (faces turning more than BOX_CREASE, or open
    edges) as 3D segments, the planar face on each side, and the planar face of every triangle of those parts."""
    keep, fobj, n, F, P = M["keep"], M["fobj"], M["n"], M["F"], M["P"]
    metal = np.array([(k[0][6:] if k[0].startswith("lvl") else k[0]).startswith("metal") for k in keep])
    tri = np.flatnonzero(metal[fobj])
    face_of = np.full(len(F), -1, np.int64)
    if not len(tri):
        return dict(seg=np.zeros((0, 2, 3)), faces=np.zeros((0, 2), np.int64), face_of=face_of)
    part, boxy = boxy_parts(M, tri)
    tri, part = tri[boxy], part[boxy]
    # planar faces: same part, same normal, same plane
    pk = np.concatenate([part[:, None], np.round(n[tri] * 1000).astype(np.int64),
                         np.round(np.einsum("ij,ij->i", n[tri], P[F[tri, 0]]) * 10).astype(np.int64)[:, None]], 1)
    _, fid = np.unique(pk, axis=0, return_inverse=True)
    face_of[tri] = fid.ravel()
    q = np.round(P / 0.05).astype(np.int64)
    edges = {}
    for t in tri:
        f = F[t]
        for a, b in ((f[0], f[1]), (f[1], f[2]), (f[2], f[0])):
            ka, kb = tuple(q[a]), tuple(q[b])
            key = (int(face_of[t] >= 0),) + (ka + kb if ka <= kb else kb + ka)
            e = edges.setdefault(key, [a, b, []]); e[2].append(t)
    seg, faces = [], []
    cos = math.cos(math.radians(BOX_CREASE))
    for a, b, ts in edges.values():
        if len(ts) == 2 and abs(float(n[ts[0]] @ n[ts[1]])) >= cos:
            continue
        seg.append((P[a], P[b])); faces.append((face_of[ts[0]], face_of[ts[1]] if len(ts) > 1 else face_of[ts[0]]))
    return dict(seg=np.array(seg, float).reshape(-1, 2, 3), faces=np.array(faces, np.int64).reshape(-1, 2), face_of=face_of)


def add_box_creases(lines, M, v, W, H, az):
    """Draw the boxy metal parts' sharp edges where the z-buffer shows one of the edge's own faces right at it (so an
    edge hidden behind the part's own thin plate stays hidden), leaving out what is drawn already (within 2 px)."""
    B = M.get("_box")
    if B is None or not len(B["seg"]):
        return 0
    from skimage.draw import line as skline
    fid, c = v["_fid"], v["_c"]
    X, Y, Z = axes(az)
    face = np.where(fid >= 0, B["face_of"][np.clip(fid, 0, None)], -1)
    drawn = np.zeros((H, W), bool)

    def mark(pts):
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            rr, cc = skline(int(round(y0)), int(round(x0)), int(round(y1)), int(round(x1)))
            ok = (rr >= 0) & (rr < H) & (cc >= 0) & (cc < W)
            drawn[rr[ok], cc[ok]] = True
    for pls in lines.values():
        for pts in pls:
            mark(pts)
    near = ndi.binary_dilation(drawn, iterations=2)
    seg = B["seg"]
    A2 = np.stack([(seg[:, 0] @ X - c[0]) * PXCM + W / 2, (c[1] - seg[:, 0] @ Y) * PXCM + H / 2], 1)
    B2 = np.stack([(seg[:, 1] @ X - c[0]) * PXCM + W / 2, (c[1] - seg[:, 1] @ Y) * PXCM + H / 2], 1)
    added = 0
    for i in np.argsort(-np.hypot(*(B2 - A2).T), kind="stable"):
        L = float(np.hypot(*(B2[i] - A2[i])))
        if L < MIN_LEN:
            continue
        t = np.linspace(0, 1, int(math.ceil(L / 0.5)) + 1)
        S = A2[i][None, :] * (1 - t[:, None]) + B2[i][None, :] * t[:, None]
        jx, jy = S[:, 0].astype(np.int64), S[:, 1].astype(np.int64)
        f1, f2 = B["faces"][i]
        seen = np.zeros(len(S), bool)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                ff = face[np.clip(jy + dy, 0, H - 1), np.clip(jx + dx, 0, W - 1)]
                seen |= (ff == f1) | (ff == f2)
        new = seen & ~near[np.clip(jy, 0, H - 1), np.clip(jx, 0, W - 1)]
        k = 0
        while k < len(new):
            if not new[k]:
                k += 1; continue
            j = k
            while j + 1 < len(new) and new[j + 1]:
                j += 1
            if (t[j] - t[k]) * L >= MIN_LEN:
                p3 = seg[i, 0] + (seg[i, 1] - seg[i, 0]) * (t[k] + t[j]) / 2
                zone = int(zone_of(p3[None, :])[0])
                pts = [[round(float(S[k, 0]), 1), round(float(S[k, 1]), 1)], [round(float(S[j, 0]), 1), round(float(S[j, 1]), 1)]]
                lines.setdefault(f"1:@{zone}", []).append(pts)
                mark(pts); near |= ndi.binary_dilation(drawn, iterations=2); added += 1
            k = j + 1
    return added


def clean(L):
    """Specks and thin strips take the surface of their nearest neighbour; repeated until nothing changes."""
    for _ in range(4):
        bad = np.zeros(L.shape, bool)
        for v in np.unique(L):
            if v < 0:
                continue
            m = L == v
            cc, nc = ndi.label(m)
            if nc == 0:
                continue
            area = ndi.sum(m, cc, index=np.arange(1, nc + 1))
            er = m & ~ndi.binary_erosion(m)
            per = ndi.sum(er, cc, index=np.arange(1, nc + 1))
            width = 2 * area / np.maximum(per, 1)
            small = np.flatnonzero((area < MIN_AREA) | (width < MIN_WIDTH)) + 1
            if len(small):
                bad |= np.isin(cc, small)
        if not bad.any():
            break
        idx = ndi.distance_transform_edt(bad, return_distances=False, return_indices=True)
        L = L[idx[0], idx[1]]
    return L


def chains(edges):
    """Crack edges (x0, y0, x1, y1 on the pixel grid) chained into polylines that end at junctions."""
    return [pts for pts, ids in walks(edges)]


def walks(edges):
    """chains(), each polyline with the indices of the edges it runs along, in order."""
    from collections import defaultdict
    adj = defaultdict(list)
    for i, (a, b, c, d) in enumerate(edges):
        adj[(a, b)].append(i); adj[(c, d)].append(i)
    used = np.zeros(len(edges), bool)
    out = []

    def other(i, v):
        a, b, c, d = edges[i]
        return (c, d) if (a, b) == v else (a, b)

    def walk(v, i):
        pts, ids = [v], []
        while True:
            used[i] = True; ids.append(i)
            v = other(i, v); pts.append(v)
            if len(adj[v]) != 2:
                return pts, ids
            nxt = [j for j in adj[v] if not used[j]]
            if not nxt:
                return pts, ids
            i = nxt[0]
    for v, lst in list(adj.items()):
        if len(lst) != 2:
            for i in lst:
                if not used[i]:
                    out.append(walk(v, i))
    for i in range(len(edges)):
        if not used[i]:
            a, b, c, d = edges[i]
            out.append(walk((a, b), i))
    return out


def steady(z):
    """The zones along one line, in order, without flicker. Where two surfaces of different zones meet at the same depth
    (the east block's roof against the tower's wall), the nearer side flips from pixel to pixel, so the line came out in
    1 to 6 px scraps per zone, each dropped as too short (Vittorio, Dec 7: the roof's line missing everywhere). Three or
    more runs in a row shorter than MIN_RUN, together at least twice MIN_RUN long, become one run of their most common
    zone. Everything else keeps its zone, so lines that never flickered come out as before. Returns the zones and, per
    edge, whether it was in such a stretch (a seam: straightened with TOL_SEAM, since the z-buffer notches it)."""
    runs = []
    for v in z:
        if runs and runs[-1][0] == v:
            runs[-1][1] += 1
        else:
            runs.append([v, 1])
    out, i = [], 0
    while i < len(runs):
        j = i
        while j < len(runs) and runs[j][1] < MIN_RUN:
            j += 1
        if j - i >= 3 and sum(n for _, n in runs[i:j]) >= 2 * MIN_RUN:
            cnt = {}
            for v, n in runs[i:j]:
                cnt[v] = cnt.get(v, 0) + n
            out.append([max(cnt, key=lambda q: (cnt[q], q)), sum(n for _, n in runs[i:j]), True])
            i = j
        elif j > i:
            out.extend([v, n, False] for v, n in runs[i:j]); i = j
        else:
            out.append([runs[i][0], runs[i][1], False]); i += 1
    return [v for v, n, f in out for _ in range(n)], [f for v, n, f in out for _ in range(n)]


def lean(M, v, W, H, az):
    fid, zb, c = v["_fid"], v["_zb"], v["_c"]
    L = np.where(fid >= 0, M["_lab"][np.clip(fid, 0, None)], -1)
    L = clean(L)
    Zf = np.where(np.isfinite(zb), zb, -1e9)
    X, Y, Z = axes(az)
    ii, jj = np.nonzero(L >= 0)
    uu = (jj + 0.5 - W / 2) / PXCM + c[0]
    vv = c[1] - (ii + 0.5 - H / 2) / PXCM
    band = np.zeros(L.shape, np.int8)
    band[ii, jj] = zone_of(np.outer(uu, X) + np.outer(vv, Y) + np.outer(zb[ii, jj], Z))     # each line takes the zone of its nearer side
    raw = {"1": ([], []), "2": ([], [])}       # per kind: the crack edges and the zone of each edge's nearer side

    def add(la, lb, za, zbb, ba, bb, x0, y0, x1, y1):
        diff = (la != lb) | ((la >= 1000) & (la < 2000) & (np.abs(za - zbb) > DEPTH_STEP))
        prof = (la < 0) | (lb < 0) | (np.abs(za - zbb) > PROFILE)
        front = np.where(za >= zbb, ba, bb)
        for k in np.flatnonzero(diff.ravel()):
            e, z = raw["2" if prof.ravel()[k] else "1"]
            e.append((int(x0.ravel()[k]), int(y0.ravel()[k]), int(x1.ravel()[k]), int(y1.ravel()[k])))
            z.append(int(front.ravel()[k]))

    ys, xs = np.mgrid[0:H, 0:W - 1]
    add(L[:, :-1], L[:, 1:], Zf[:, :-1], Zf[:, 1:], band[:, :-1], band[:, 1:], xs + 1, ys, xs + 1, ys + 1)
    ys, xs = np.mgrid[0:H - 1, 0:W]
    add(L[:-1, :], L[1:, :], Zf[:-1, :], Zf[1:, :], band[:-1, :], band[1:, :], xs, ys + 1, xs + 1, ys + 1)
    groups = {}
    for cls, (edges, zones) in raw.items():
        zones = np.array(zones, np.int64)
        seam = np.zeros(len(edges), bool)
        for pts, ids in walks(edges):
            zones[ids], seam[ids] = steady(zones[ids].tolist())
        for e, f, sm in zip(edges, zones.tolist(), seam.tolist()):
            g = groups.setdefault((cls, f), ([], []))
            g[0].append(e); g[1].append(sm)
    lines = {}
    for (cls, f), (edges, seam) in groups.items():
        if f == 0:
            continue
        seam = np.array(seam, bool)
        out = []
        for pts, ids in walks(edges):
            P = np.array(pts, float)
            P = approximate_polygon(P, TOL_SEAM if seam[ids].mean() > 0.5 else TOL)
            if len(P) < 2:
                continue
            if np.hypot(*np.diff(P, axis=0).T).sum() < MIN_LEN:
                continue
            out.append([[round(float(x), 1), round(float(y), 1)] for x, y in P])
        lines[f"{cls}:@{f}"] = out
    add_box_creases(lines, M, v, W, H, az)
    return lines


def main(glb, out):
    t0 = time.time()
    js, prims = load(glb)
    M = prepare(prims)
    M["_lab"] = face_labels(M)
    M["_box"] = box_creases(M)
    P = M["P"]
    cx3 = (P.min(0) + P.max(0)) / 2
    W = H = int(math.ceil(np.linalg.norm(P.max(0) - P.min(0)) * PXCM)) + 40
    res = {"W": W, "H": H, "px_per_cm": PXCM, "views": []}
    for k in range(8):
        az = 45 + 45 * k
        v = view(M, az, W, H, cx3)
        v["lines"] = lean(M, v, W, H, az)
        for key in ("_fid", "_zb", "_c"):
            v.pop(key)
        v["az"] = az
        res["views"].append(v)
        print(f"view {k}: " + ", ".join(f"{kk} {len(vv)}" for kk, vv in sorted(v["lines"].items())), f"{time.time() - t0:.0f}s", flush=True)
    json.dump(res, open(out, "w"))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
