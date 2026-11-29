#!/usr/bin/env bash
# Rebuilds the rev A board end to end; stops at the first failing step.
set -euo pipefail
cd "$(dirname "$0")"

KICAD_APP="${KICAD_APP:-$HOME/Applications/KiCad/KiCad.app}"
KICAD_PYTHON="$KICAD_APP/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3"
KICAD_CLI="$KICAD_APP/Contents/MacOS/kicad-cli"

echo "== circuit + ERC";        .venv/bin/python circuit.py 2>&1 | grep -E "errors found" || true
echo "== design checks";        .venv/bin/python checks.py | tail -1
echo "== power simulation";     python3 sim/run.py | tail -1
echo "== placement";            "$KICAD_PYTHON" layout.py 2>&1 | grep -E "^placed|room|overlap|leaves"
echo "== routing";              "$KICAD_PYTHON" route.py 2>&1 | grep -E "^(routed|attempt|routing|small)"
echo "== DRC"
"$KICAD_CLI" pcb drc --severity-all --format json -o out/drc.json out/zbusb.kicad_pcb >/dev/null
python3 - <<'PY'
import json, sys
report = json.load(open("out/drc.json"))
errors = [v for v in report["violations"] if v["severity"] == "error"]
print(f"{len(errors)} errors, {len(report['violations']) - len(errors)} warnings, "
      f"{len(report['unconnected_items'])} unconnected")
sys.exit(1 if errors or report["unconnected_items"] else 0)
PY
echo "== JLCPCB files";         python3 fab.py
echo "== gerber check";         .venv/bin/python -W ignore gerber_check.py | tail -1
echo "== gerber cross-check";   .venv/bin/python -W ignore gerber_crosscheck.py | tail -1
echo "== fault injection";      .venv/bin/python -W ignore gerber_faults.py | tail -1
echo "== flashing diagram";     .venv/bin/python flash_diagram.py
echo "== renders"
"$KICAD_CLI" pcb render --side top --width 1400 --height 1000 --background opaque -o out/render-top.png out/zbusb.kicad_pcb >/dev/null
"$KICAD_CLI" pcb render --side bottom --width 1400 --height 1000 --background opaque -o out/render-back.png out/zbusb.kicad_pcb >/dev/null
"$KICAD_CLI" pcb render --rotate "-35,0,30" --perspective --quality high --width 1400 --height 1100 --background opaque \
  -o out/render-iso.png out/zbusb.kicad_pcb >/dev/null
