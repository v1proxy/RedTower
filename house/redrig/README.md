# redrig: the agent rig in Home Assistant

Red Tower has an always-on Ubuntu machine, **redrig**, that runs Claude for the house's tasks and agents, a local
model through [Ollama](https://ollama.com), and Blender renders. A small gateway on the rig keeps count of the tokens,
for the local model and for Claude, and reports the GPU, and Home Assistant reads it every 30 seconds: tokens and cost
for Claude and for the local model, the GPU's temperature, load and memory, the renders running, and whether the rig
is paused. It also tells Home Assistant how many cores Claude and the rig's jobs keep busy, for the dashboard's
Compute, and a second package does the same for a laptop. Every night the rig also backs itself up to the Home
Assistant box's disk.

This module is the Home Assistant side: the sensors, what the rig has to answer for them, how Home Assistant reaches
it, and the two Home Assistant settings the rig's backup depends on.

## 1. What is here

```
house/redrig/
  README.md          this guide
  ha/
    redrig.yaml      the rig's sensors, as a Home Assistant package
    tracker.yaml     a laptop's compute, from the tracker app (optional, section 6)
```

## 2. What you get

Seventeen entities from one RESTful source, named after a rig called redrig:

| Entity | What it shows |
|---|---|
| `sensor.redrig_tokens_in`, `sensor.redrig_tokens_out` | the local model's tokens, all time (total increasing) |
| `sensor.redrig_tokens_in_today`, `sensor.redrig_tokens_out_today` | the local model's tokens today |
| `sensor.redrig_llm_requests` | requests to the local model, all time |
| `sensor.redrig_claude_tokens_in`, `sensor.redrig_claude_tokens_out` | Claude's tokens, all time; tokens in count cache reads and writes |
| `sensor.redrig_claude_tokens_in_today`, `sensor.redrig_claude_tokens_out_today` | Claude's tokens today |
| `sensor.redrig_claude_cost_today`, `sensor.redrig_claude_cost` | Claude's cost in USD, today and all time |
| `sensor.redrig_gpu_temperature`, `sensor.redrig_gpu_load`, `sensor.redrig_gpu_memory_used` | the GPU |
| `sensor.redrig_renders_running` | Blender renders in progress |
| `sensor.redrig_compute` | the cores that Claude and the rig's jobs keep busy now, with the tracker's other figures as attributes (section 6) |
| `binary_sensor.redrig_paused` | on while the rig is paused |

## 3. What the rig has to answer

The package reads `GET http://<rig>:11434/rig/stats`. On Red Tower a gateway on the rig answers it: it takes
Ollama's port, forwards every request to Ollama behind it, counts the tokens on the way through into a small
database, and turns requests away while the rig is paused. The gateway lives on the rig and is not in this repository
yet; anything that answers with this JSON works:

```json
{
  "paused": false,
  "today":    {"requests": 4, "tokens_in": 74, "tokens_out": 918},
  "all_time": {"requests": 4, "tokens_in": 74, "tokens_out": 918},
  "claude": {
    "today":    {"tokens_in": 42294, "tokens_out": 93, "cost_usd": 0.0063},
    "all_time": {"tokens_in": 42294, "tokens_out": 93, "cost_usd": 0.0063}
  },
  "gpu": {"temp_c": 33.0, "util_pct": 0.0, "mem_used_mib": 5459.0},
  "renders_running": 0,
  "tracker": {"live": true, "age_s": 2, "cores": 5.04, "cpu_pct": 42.0, "threads": 12, "gpu_pct": 0.0, "mem_gb": 2.0,
              "mem_pct": 12, "procs": 4, "tasks": 4, "control": "running", "top": "RedTower Assistant"}
}
```

Red Tower's gateway answers with more than the package reads (the last hour, counts per model, CPU and memory,
Claude's cache reads and writes, combined totals), for sensors worth adding later.

## 4. Reach the rig from Home Assistant

Over Tailscale. On Red Tower, Home Assistant sits on the IoT network, and IoT can't open connections into the trusted
network, where the rig is wired for now. Tailscale goes around that, and the rig keeps its Tailscale address when it
moves to IoT, so the package never has to change.

- Home Assistant needs the Tailscale add-on. Red Tower runs it with kernel networking (`userspace_networking: false`),
  so Home Assistant reaches tailnet addresses directly.
- Your tailnet policy has to let Home Assistant reach the rig's port 11434 (Tailscale's default policy does), and so
  does the rig's own firewall, if it runs one.
- Check it before you restart: from any machine on the tailnet, `curl http://<rig>:11434/rig/stats` should print the
  JSON above.

## 5. Install

1. Your `configuration.yaml` has to load a packages folder (Red Tower's does):

   ```yaml
   homeassistant:
     packages: !include_dir_named packages
   ```

   Then the package doesn't touch `configuration.yaml` at all, and its `rest:` can't collide with another one there.
2. Copy [`ha/redrig.yaml`](ha/redrig.yaml) into `config/packages/` and replace `RIG_TAILSCALE_IP` with the rig's
   Tailscale address (`tailscale ip -4` on the rig).
3. Developer tools, **YAML**, **Check configuration**, then restart Home Assistant. The RESTful integration only
   loads at a restart. Once it is loaded, later edits to the file take effect with the `rest.reload` action, without
   a restart.

## 6. Compute, for the dashboard's IN/OUT

The dashboard's In and out card ([`../dashboard`](../dashboard/README.md)) shows Compute as the cores that Claude and
its jobs keep busy, machine by machine. Two sensors feed it; each has the cores as its state and the tracker's other
figures as attributes: `live`, `age_s`, `cpu_pct` (of all the machine's threads), `threads`, `gpu_pct`, `mem_gb`,
`mem_pct`, `procs`, `tasks`, `control` (running or paused) and `top` (the busiest project).

- **`sensor.redrig_compute`**, in `redrig.yaml`, from the `tracker` block of `/rig/stats`. On Red Tower the rig's
  tracker sends the rig's processes, sorted into projects and tasks, to the Claude Process Tracker app every 5
  seconds and saves the same rows on the rig, and the gateway answers them. A job counts when the tracker can name
  it: started with `RIG_PROJECT` and `RIG_TASK` set, a tagged service, Claude Code and what it starts, the local
  model, a Blender render. Cores are `cpu_pct` times `threads` over 100, so machines of any size add up.
- **`sensor.laptop_compute`**, in `tracker.yaml`, for a laptop. The laptop's tracker sends its numbers only to the
  tracker app, so Home Assistant reads them there, from a read-only page beside the app (on Red Tower `ha.php`, with
  its own key; the app is not in this repository). The page answers `{"laptop": {...}}` with the same fields plus
  `home`: true while the laptop's last report came from the same public address as the rig's, so the laptop counts
  only while it is in the house. A VPN on the laptop reads as away.

To add the laptop's: copy [`ha/tracker.yaml`](ha/tracker.yaml) into `config/packages/`, replace `TRACKER_HOST`, add
the page's key to `secrets.yaml` as `tracker_read_key: <key>`, then Check configuration and run `rest.reload`.

Claude itself thinks in the cloud, so a machine where Claude only waits reads close to 0: the cores count what the
machine runs itself (renders, the local model, scripts and builds).

## 7. The rig's backup to Home Assistant's disk

On Red Tower the rig backs itself up every night with [restic](https://restic.net) to the Home Assistant Yellow's SSD,
through the official **Samba share** add-on. The backup itself is set up on the rig; on the Home Assistant side, two
things matter:

- **Mount the share by Home Assistant's LAN address, not its Tailscale name.** The Samba add-on only accepts the
  networks in its `allow_hosts`, which are the private LAN ranges by default. With the Tailscale add-on on kernel
  networking, a client on the tailnet arrives from its 100.x address, and Samba drops it as soon as it connects (a
  NetBIOS negative session response, `83 00 00 01 81`). Port 445 looks open; the share isn't. From the trusted
  network, the LAN address works, because trusted can reach IoT.
- **Keep Share folder off in Home Assistant's automatic backups** (Settings, System, Backups, Backup data).
  Otherwise every Home Assistant backup copies the rig's whole backup repository.

Keep the restic password somewhere other than the rig, such as a password manager: without it, the backups can't
be restored.

## 8. Quirks

- The today sensors and Claude's cost today go back to zero at the rig's midnight, so they have no state class; the
  all-time ones are total increasing (cost is total, as Home Assistant requires for money).
- The GPU's temperature arrives in °C and Home Assistant shows it in your unit system.
- The GPU's memory drops to a few MiB a few minutes after the last request: Ollama unloads the model when it sits
  idle.
