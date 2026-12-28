# SPDX-License-Identifier: MIT
"""Fault injection for gerber_check.py (pygerber) and gerber_crosscheck.py (gerbonara): each fault
is applied to a copy of out/fab/gerbers, and both checkers must then fail with the matching
message. Exit code 1 if any fault slips through either.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
GERBERS = HERE / "out" / "fab" / "gerbers"
NEW_APERTURE = "%ADD99C,0.300000*%"
CHECKERS = ("gerber_check.py", "gerber_crosscheck.py")  # pygerber, then gerbonara


def draw(name, *points):
    """Adds a 0.3 mm copper draw through board points (KiCad mm) to a gerber layer."""
    def edit(text):
        last = [m.end() for m in re.finditer(r"%ADD\d+[^\n]*\n", text)][-1]
        text = text[:last] + NEW_APERTURE + "\n" + text[last:]
        moves = "D99*\n" + "".join(f"X{round((100 + x) * 1e6)}Y{round(-(100 + y) * 1e6)}D0{1 if i else 2}*\n"
                                    for i, (x, y) in enumerate(points))
        return text.replace("M02*", moves + "M02*")
    return name, edit


def drop_draws_with(name, aperture_size):
    """Removes every draw made with the aperture of that diameter (e.g. all 0.8 mm power tracks)."""
    def edit(text):
        codes = set(re.findall(rf"%ADD(\d+)C,{aperture_size:.6f}\*%", text))  # via pads and conductors differ
        out, current = [], None
        for line in text.splitlines(keepends=True):
            select = re.fullmatch(r"D(\d+)\*\n?", line)
            if select and int(select.group(1)) >= 10:
                current = select.group(1)
            if current in codes and line.rstrip().endswith("D01*"):
                line = line.replace("D01*", "D02*")  # move without drawing
            out.append(line)
        return "".join(out)
    return name, edit


def drop_line(name, line_text):
    def edit(text):
        assert line_text + "\n" in text, f"{line_text} not in {name}"
        return text.replace(line_text + "\n", "", 1)
    return name, edit


def drop_first_flash(name):
    def edit(text):
        match = re.search(r"^X-?\d+Y-?\d+D03\*\n", text, re.MULTILINE)
        return text[:match.start()] + text[match.end():]
    return name, edit


FAULTS = [
    ("0.8 mm power tracks cut", drop_draws_with("zbusb-F_Cu.gtl", 0.8), "no open"),
    ("USB-C input VBUS bridged to CC1", draw("zbusb-F_Cu.gtl", (6.78, 23.5), (6.78, 22.5)), "no short"),
    ("VOUT spine via not drilled", drop_line("zbusb-PTH.drl", "X134.6Y-126.0"), "no open"),
    ("a pad without solder paste", drop_first_flash("zbusb-F_Paste.gtp"), "solder paste"),
    ("a tooling hole lost", drop_line("zbusb-NPTH.drl", "X144.5Y-101.5"), "tooling holes"),
    ("a track under the antenna", draw("zbusb-B_Cu.gbl", (15.0, 2.0), (20.0, 2.0)), "antenna"),
]


def caught_by(checker, gerbers, title, expected):
    result = subprocess.run([sys.executable, "-W", "ignore", str(HERE / checker)], capture_output=True, text=True,
                            env={**os.environ, "GERBER_DIR": str(gerbers)})
    failed = [line for line in result.stdout.splitlines() if line.startswith("FAIL")]
    caught = result.returncode != 0 and any(expected in line for line in failed)
    print(f"{'CAUGHT' if caught else 'MISSED'}  [{checker.split('.')[0]}] {title}: "
          f"{failed[0][6:90] if failed else 'no failure reported'}", flush=True)
    return caught


def main():
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
        runs = []
        for index, (title, (name, edit), expected) in enumerate(FAULTS):
            copy = Path(folder) / str(index)
            shutil.copytree(GERBERS, copy)
            path = copy / name
            path.write_text(edit(path.read_text()))
            runs += [pool.submit(caught_by, checker, copy, title, expected) for checker in CHECKERS]
        caught = sum(run.result() for run in runs)
    print(f"\n{caught} of {len(runs)} injected faults caught")
    sys.exit(0 if caught == len(runs) else 1)


if __name__ == "__main__":
    main()
