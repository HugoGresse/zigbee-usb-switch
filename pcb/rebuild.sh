#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Places and routes the board again, then rewrites everything in out/.
# Freerouting is not deterministic: the result is a new board, not the rev A that was built.
set -euo pipefail
cd "$(dirname "$0")"

VENV_PYTHON="${VENV_PYTHON:-../.venv/bin/python}"
eval "$(python3 kicad_paths.py)"

echo "== circuit";          "$VENV_PYTHON" circuit.py 2>&1 | grep "errors found"
echo "== placement";        "$KICAD_PYTHON" layout.py
echo "== routing";          "$KICAD_PYTHON" route.py
echo "== JLCPCB files";     "$VENV_PYTHON" fab.py
echo "== flashing diagram"; "$VENV_PYTHON" flash_diagram.py
echo "== gerber preview";   "$VENV_PYTHON" -W ignore gerber_check.py | tail -1
echo "== renders"
render() { "$KICAD_CLI" pcb render -o "out/render-$1.png" "${@:2}" out/zbusb.kicad_pcb >/dev/null; }
render top --background opaque --side top --width 1400 --height 1000
render back --background opaque --side bottom --width 1400 --height 1000
render iso --rotate "-35,0,30" --perspective --zoom 0.8 --quality high --width 1400 --height 1000 --background transparent
echo "== verification";     "$VENV_PYTHON" verify.py
