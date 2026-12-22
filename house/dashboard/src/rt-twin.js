/* ---- part C: the Digital Twin refresh (Dec 22, 2026) ----
 * Why the model went stretched and pixelated until a full reload: the 3D card (floor3dpro-axo-card) sizes its picture
 * when the model finishes loading, and skips that step when its box has the same size as at its last build. After a
 * rebuild (a change to the dashboard, a card rebuilt in place) the new picture so stays at the browser's default
 * 300 x 150 px with a square camera, and the page stretches it over the whole card. On a normal (not panel) view the
 * card never watches its box either, so a box that changes size later keeps the old picture.
 * Card option `refresh` (on the 3D card):
 *   auto (default)  a rebuild always sizes its picture, and the picture follows its box whenever the box changes or
 *                   stops matching it, so the stretched model never shows. If that can't fix it (WebGL lost), the
 *                   cover below comes up.
 *   button          when the picture doesn't match its box, the cover comes up: the last good frame of the model
 *                   (kept on each device, every two minutes while it is right), else /local/floor3d/twin-still.jpg,
 *                   never stretched, with a Refresh model button in the middle. The button sizes the picture again,
 *                   or rebuilds the 3D view if WebGL was lost.
 * In both modes an alarm (the card's security_alarm_entity, default binary_sensor.red_tower_alarm, on) refreshes at
 * once, so the alarm view is never covered. The card's own file is untouched: this works on it from outside.
 */
(() => {
  if (window.__rtTwin) return;
  const TAG = "floor3dpro-axo-card";
  const KEY = "rt_twin_frame_v1";
  const STILL = "/local/floor3d/twin-still.jpg";
  const GRAB_EVERY = 120000;
  const test = window.__RT_TWIN_TEST || null;
  const watched = new Set();
  const api = window.__rtTwin = { watched, block: "twin-refresh 1" };
  const log = (...a) => { if (test) console.log("rt-twin", ...a); };
  const DEFAULT_MODE = "auto";
  const modeOf = el => (el._config && el._config.refresh) || DEFAULT_MODE;
  const alarmOn = el => {
    const id = (el._config && el._config.security_alarm_entity) || "binary_sensor.red_tower_alarm";
    const s = el._hass && el._hass.states && el._hass.states[id];
    return !!s && s.state === "on";
  };
  // ok | size (the picture doesn't match its box) | lost (WebGL context lost) | na (loading, hidden, not ready)
  function state(el) {
    const r = el._renderer, cam = el._camera;
    if (!el.isConnected || !el._modelready || !r || !cam || !r.domElement) return "na";
    const c = r.domElement, b = c.parentElement;
    if (!b) return "na";
    const w = b.clientWidth, h = b.clientHeight;
    if (!w || !h) return "na";
    try { const gl = r.getContext(); if (gl && gl.isContextLost && gl.isContextLost()) return "lost"; } catch (_) { /* no context */ }
    const pr = r.getPixelRatio ? r.getPixelRatio() : 1;
    if (Math.abs(c.width - Math.floor(w * pr)) > 1 || Math.abs(c.height - Math.floor(h * pr)) > 1) return "size";
    if (Math.abs(c.clientWidth - w) > 1 || Math.abs(c.clientHeight - h) > 1) return "size";
    if (Math.abs(cam.aspect - w / h) > 0.01 * (w / h)) return "size";
    return "ok";
  }
  function resize(el) {
    el._lastResizeW = el._lastResizeH = null;
    try { el._resizeCanvas(); } catch (e) { log("resize failed", e && e.message); }
    try { el._requestRender && el._requestRender("rt-refresh"); } catch (_) { /* nothing to draw yet */ }
  }
  function rebuild(el) {
    el._lastResizeW = el._lastResizeH = null;
    try { el.rerender(); } catch (e) { log("rebuild failed", e && e.message); }
  }
  const frames = n => new Promise(res => { const f = () => (n-- > 0 ? requestAnimationFrame(f) : res()); f(); });
  const until = (fn, ms) => new Promise(res => { const t0 = Date.now(); const f = () => (fn() || Date.now() - t0 > ms ? res(fn()) : setTimeout(f, 150)); f(); });

  // ---- the last good frame: the sky behind, the model, the weather in front, as one picture per device ----
  let saved = null;
  try { saved = localStorage.getItem(KEY); } catch (_) { /* no storage here */ }
  function grab(el) {
    if (state(el) !== "ok" || document.hidden) return;
    const r = el._renderer, c = r.domElement;
    // at the picture's own resolution (device pixels), at most 2000 px wide
    const k = Math.min(1, 2000 / c.width), W = Math.round(c.width * k), H = Math.round(c.height * k);
    const o = document.createElement("canvas"); o.width = W; o.height = H;
    const x = o.getContext("2d");
    x.fillStyle = el._rtBgCol || (el._config && el._config.backgroundColor !== "transparent" && el._config.backgroundColor) || "#000000";
    x.fillRect(0, 0, W, H);
    const fx = el._rtW;
    try {
      if (fx && fx.bv && fx.bv.width) x.drawImage(fx.bv, 0, 0, W, H);
      // draw a frame now and copy it in the same task, before the browser clears the WebGL buffer
      if (typeof el._render === "function") el._render(); else r.render(el._scene, el._camera);
      x.drawImage(c, 0, 0, W, H);
      if (fx && fx.cv && fx.cv.width) x.drawImage(fx.cv, 0, 0, W, H);
    } catch (e) { log("grab failed", e && e.message); return; }
    el.__rtGrab = Date.now();
    o.toBlob(b => {
      if (!b) return;
      const fr = new FileReader();
      fr.onload = () => { saved = fr.result; try { localStorage.setItem(KEY, saved); } catch (_) { /* full: keep it in memory */ } log("frame kept", W, H, saved.length); };
      fr.readAsDataURL(b);
    }, "image/jpeg", 0.85);
  }

  // ---- the cover: the still picture and the Refresh button in the middle ----
  const CSS = `.rt-twin-cover{position:absolute;inset:0;z-index:1;display:none;place-items:center;background-color:#000;
      background-position:center;background-size:cover;background-repeat:no-repeat;pointer-events:auto;cursor:default}
    .rt-twin-cover.on{display:grid}
    .rt-twin-cover button{display:flex;align-items:center;gap:10px;padding:13px 20px 13px 16px;margin:0;cursor:pointer;
      background:rgba(17,17,19,0.94);color:#F3F1EC;border:1px solid #C9CBCF;border-radius:0;
      font:500 12px/1 "IBM Plex Mono",ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase;
      -webkit-tap-highlight-color:transparent;touch-action:manipulation;transition:border-color 160ms ease,background-color 160ms ease}
    .rt-twin-cover button:hover,.rt-twin-cover button:focus-visible{border-color:#F3F1EC;background:rgba(28,28,30,0.96);outline:none}
    .rt-twin-cover button[disabled]{cursor:progress;color:#9B9DA1;border-color:#45474D}
    .rt-twin-cover svg{width:16px;height:16px;flex:none}
    .rt-twin-cover button[disabled] svg{animation:rt-twin-spin 1s linear infinite}
    @keyframes rt-twin-spin{to{transform:rotate(360deg)}}`;
  const ICON = '<svg viewBox="0 0 24 24" aria-hidden="true"><path fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="square" d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3M19.5 4.5v4h-4"/></svg>';
  function cover(el) {
    const box = el._content;
    if (!box) return null;
    let cv = el.__rtCover;
    if (cv && cv.node.isConnected && cv.node.parentElement === box) return cv;
    const root = box.getRootNode();
    if (root && root !== document && root.appendChild && !(root.getElementById && root.getElementById("rt-twin-css"))) {
      const st = document.createElement("style"); st.id = "rt-twin-css"; st.textContent = CSS; root.appendChild(st);
    }
    // the cover fills the card's box: make the box its reference (the weather and alarm layers already fill that box)
    if (getComputedStyle(box).position === "static") box.style.position = "relative";
    const node = document.createElement("div");
    node.className = "rt-twin-cover";
    node.innerHTML = `<button type="button" aria-label="Refresh the 3D model">${ICON}<span>Refresh model</span></button>`;
    // the card reads clicks and drags on its box: keep the cover's own away from it
    const stop = e => e.stopPropagation();
    for (const t of ["pointerdown", "pointerup", "pointermove", "mousedown", "mouseup", "mousemove", "touchstart", "touchmove", "touchend", "wheel", "dblclick", "click", "keydown", "contextmenu"]) node.addEventListener(t, stop);
    const btn = node.querySelector("button");
    btn.addEventListener("click", e => { e.preventDefault(); refresh(el); });
    box.appendChild(node);
    cv = el.__rtCover = { node, btn, label: btn.querySelector("span"), on: false, busy: false };
    return cv;
  }
  function show(el, why) {
    const cv = cover(el);
    if (!cv || cv.on) return;
    const imgs = [saved ? `url("${saved}")` : null, `url("${STILL}")`].filter(Boolean).join(",");
    cv.node.style.backgroundImage = imgs;
    cv.node.classList.add("on"); cv.on = true;
    cv.label.textContent = "Refresh model"; cv.btn.disabled = false;
    log("cover on", why);
  }
  function hide(el) {
    const cv = el.__rtCover;
    if (!cv || !cv.on) return;
    cv.node.classList.remove("on"); cv.on = false; cv.busy = false;
    log("cover off");
  }
  async function refresh(el) {
    const cv = cover(el);
    if (!cv || cv.busy) return;
    cv.busy = true; cv.btn.disabled = true; cv.label.textContent = "Refreshing";
    let s = state(el);
    if (s === "size" || s === "na") { resize(el); await frames(3); s = state(el); }
    if (s !== "ok") {
      rebuild(el);
      await until(() => state(el) !== "na", 30000);
      if (state(el) === "size") { resize(el); await frames(3); }
      s = state(el);
    }
    cv.busy = false;
    if (s === "ok") { hide(el); setTimeout(() => grab(el), 600); }
    else { cv.btn.disabled = false; cv.label.textContent = "Try again"; }
  }

  // ---- watching each card ----
  function check(el) {
    if (!el.isConnected) { watched.delete(el); return; }
    const s = state(el);
    if (s === "na") return;
    const cv = el.__rtCover;
    if (s === "ok") {
      el.__rtTries = 0;
      if (cv && cv.on && !cv.busy) hide(el);
      // the first frame a few seconds in, once the labels and the sky are drawn; then every two minutes
      if (!el.__rtGrab) el.__rtGrab = Date.now() - GRAB_EVERY + 3000;
      else if (Date.now() - el.__rtGrab > GRAB_EVERY) grab(el);
      return;
    }
    if (cv && cv.busy) return;
    if (alarmOn(el) || (modeOf(el) === "auto" && (el.__rtTries || 0) < 2)) {
      el.__rtTries = (el.__rtTries || 0) + 1;
      log("fix", s, el.__rtTries);
      if (s === "lost") { rebuild(el); return; }
      resize(el);
      frames(3).then(() => check(el));
      return;
    }
    show(el, s);
  }
  function watch(el) {
    if (!el || watched.has(el)) return;
    watched.add(el);
    const hook = () => {
      if (!el._content) return setTimeout(hook, 500);
      if (el.__rtRO) return;
      el.__rtRO = new ResizeObserver(() => { clearTimeout(el.__rtROt); el.__rtROt = setTimeout(() => check(el), 60); });
      el.__rtRO.observe(el._content);
    };
    hook();
  }
  customElements.whenDefined(TAG).then(() => {
    const P = customElements.get(TAG).prototype;
    // a rebuild sizes its new picture even when its box kept its size
    const d = P.display3dmodel;
    if (typeof d === "function" && !d.__rt) {
      P.display3dmodel = function (...a) {
        if (modeOf(this) === "auto" || alarmOn(this)) this._lastResizeW = this._lastResizeH = null;
        return d.apply(this, a);
      };
      P.display3dmodel.__rt = 1;
    }
    // the card sizes its picture here when the model is ready: look right after, so a picture that missed it is caught at once
    const rc = P._resizeCanvas;
    if (typeof rc === "function" && !rc.__rt) {
      P._resizeCanvas = function (...a) { const r = rc.apply(this, a); setTimeout(() => { try { watch(this); check(this); } catch (_) { /* later */ } }, 0); return r; };
      P._resizeCanvas.__rt = 1;
    }
    const cc = P.connectedCallback;
    if (typeof cc === "function" && !cc.__rt) {
      P.connectedCallback = function (...a) { const r = cc.apply(this, a); try { watch(this); setTimeout(() => check(this), 300); } catch (_) { /* later */ } return r; };
      P.connectedCallback.__rt = 1;
    }
  });
  // cards already on the page before this ran
  const deepFind = (root, depth = 0, out = []) => {
    if (!root || depth > 12) return out;
    for (const n of root.querySelectorAll("*")) {
      if (n.localName === TAG) out.push(n);
      if (n.shadowRoot) deepFind(n.shadowRoot, depth + 1, out);
    }
    return out;
  };
  const sweep = () => { try { deepFind(document).forEach(watch); } catch (_) { /* the page is still building */ } };
  customElements.whenDefined(TAG).then(() => { for (const t of [0, 2000, 6000, 15000]) setTimeout(sweep, t); });
  setInterval(() => {
    if (document.hidden) return;
    for (const el of watched) check(el);
  }, 1000);
  api.check = check; api.state = state; api.refresh = refresh; api.grab = grab;
})();
