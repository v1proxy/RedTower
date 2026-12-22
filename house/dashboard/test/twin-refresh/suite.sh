#!/bin/bash
# Headless check of the Digital Twin refresh (part C of redtower-ui.js) on a stand-in model.
#   ./suite.sh path/to/floor3dpro-card.js        (the file HACS installed, /config/www/community/floor3dpro-card/)
# Needs node with playwright (Chromium), python3 with trimesh. Every line should end in PASS.
set -u
cd "$(dirname "$0")"
HACS="${1:?usage: ./suite.sh path/to/floor3dpro-card.js}"
node ../../../floorplan/card/build_card.js "$HACS" floor3dpro-axo-card.js >/dev/null || exit 1
python3 ../../build.py >/dev/null && cp ../../www/redtower-ui/redtower-ui.js . || exit 1
python3 make_glb.py >/dev/null && python3 make_cfg.py || exit 1
export PORT=${PORT:-8766}
python3 -m http.server "$PORT" --bind 127.0.0.1 >/dev/null 2>&1 & SRV=$!
trap 'kill $SRV 2>/dev/null' EXIT
sleep 1
C='({s:window.__rtTwin.state(window.__card),cover:!!(window.__card.__rtCover&&window.__card.__rtCover.on)})'
B='(()=>{const b=window.__card.__rtCover.btn.getBoundingClientRect();return [b.x+b.width/2,b.y+b.height/2]})()'
RB='(window.__card.rerender(),1)'
NARROW="(window.__host.style.width='900px',1)"
LOSE="(window.__card._renderer.getContext().getExtension('WEBGL_lose_context').loseContext(),1)"
ALARM="(window.__card._hass.states['binary_sensor.red_tower_alarm']={state:'on',attributes:{}},1)"
run() { # name query steps expected-last-js-line
  local got; got=$(timeout 170 node shot.js "$2" "out_$1.png" "$3" 2>&1 | grep '^js> {' | tail -1)
  if [[ "$got" == *"$4"* ]]; then echo "PASS $1"; else echo "FAIL $1: $got"; fi
}
run bug_without_fix "" "[{\"js\":\"$RB\"},{\"wait\":3000},{\"js\":\"window.__stat()\"}]" '"buf":[300,150]'
run auto_rebuild "fix=auto" "[{\"js\":\"$RB\"},{\"wait\":3000},{\"js\":\"$C\"}]" '{"s":"ok","cover":false}'
run auto_box_narrower "fix=auto" "[{\"js\":\"$NARROW\"},{\"wait\":500},{\"js\":\"$C\"}]" '{"s":"ok","cover":false}'
run auto_webgl_lost "fix=auto" "[{\"js\":\"$LOSE\"},{\"wait\":5000},{\"js\":\"$C\"}]" '{"s":"ok","cover":false}'
run button_cover "fix=button" "[{\"wait\":4000},{\"js\":\"$RB\"},{\"wait\":2500},{\"js\":\"$C\"}]" '{"s":"size","cover":true}'
run button_refresh "fix=button" "[{\"wait\":4000},{\"js\":\"$RB\"},{\"wait\":2500},{\"click\":\"$B\"},{\"wait\":800},{\"js\":\"$C\"}]" '{"s":"ok","cover":false}'
run button_webgl_lost "fix=button" "[{\"js\":\"$LOSE\"},{\"wait\":2500},{\"click\":\"$B\"},{\"wait\":5000},{\"js\":\"$C\"}]" '{"s":"ok","cover":false}'
run button_alarm "fix=button" "[{\"js\":\"$RB\"},{\"wait\":2500},{\"js\":\"$ALARM\"},{\"wait\":1600},{\"js\":\"$C\"}]" '{"s":"ok","cover":false}'
