# SPDX-License-Identifier: MIT
"""Proves the committed rev A files are sound and reproducible, without touching them.

Works on a temporary copy of pcb/: rebuilds the netlist from circuit.py and the fabrication
files from the committed board, runs every check on them, then compares them with the
committed ones. The routing is not redone (Freerouting is not deterministic): the committed
.kicad_pcb is the source of truth. Exit code 1 when anything fails or differs.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from kicad_paths import kicad_cli

HERE = Path(__file__).parent
FAB = Path("out/fab")
SAME_BYTES = [Path("out/parts.json"), FAB / "zbusb-rev-a-bom.csv", FAB / "zbusb-rev-a-cpl.csv"]
GERBER_ZIP = FAB / "zbusb-rev-a-gerbers.zip"
IGNORED = shutil.ignore_patterns(".venv", "__pycache__", "firmware", "gerbers", "*.dsn", "*.ses", "*_placed.*")
GENERATED_ON = re.compile(rb"^.*(?:\bTF\.CreationDate,|\"CreationDate\":|\bdate \d{4}-\d\d-\d\d).*$", re.MULTILINE)
PYTHON = [sys.executable, "-W", "ignore"]


def without_dates(content):
    return GENERATED_ON.sub(b"", content)


def zip_contents(path):
    with zipfile.ZipFile(path) as archive:
        return {name: without_dates(archive.read(name)) for name in archive.namelist() if not name.endswith("/")}


def differences(committed, rebuilt):
    changed = [str(path) for path in SAME_BYTES if (committed / path).read_bytes() != (rebuilt / path).read_bytes()]
    before, after = zip_contents(committed / GERBER_ZIP), zip_contents(rebuilt / GERBER_ZIP)
    return changed + sorted(name for name in before.keys() | after.keys() if before.get(name) != after.get(name))


def drc_problems(report):
    errors = [violation for violation in report["violations"] if violation["severity"] == "error"]
    return errors + report["unconnected_items"]


def run(title, command, folder):
    result = subprocess.run([str(part) for part in command], cwd=folder, capture_output=True, text=True,
                            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    lines = [line for line in (result.stdout + result.stderr).splitlines() if line.strip()]
    ok = result.returncode == 0
    print(f"{'PASS' if ok else 'FAIL'}  {title}: {lines[-1] if lines else 'no output'}", flush=True)
    if not ok:
        print("\n".join(f"      {line}" for line in lines[-40:]))
    return ok


def run_all(steps, folder):
    with ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
        return all(list(pool.map(lambda step: run(*step, folder), steps)))


def verify(folder):
    drc_report = folder / "out" / "drc-verify.json"
    drc = [kicad_cli(), "pcb", "drc", "--severity-all", "--format", "json", "-o", drc_report, "out/zbusb.kicad_pcb"]
    if not run_all([("circuit, electrical rules", [*PYTHON, "circuit.py"]),
                    ("power simulation", [*PYTHON, "sim/run.py"]),
                    ("KiCad design rules", drc)], folder):
        return False
    problems = drc_problems(json.loads(drc_report.read_text()))
    print(f"{'FAIL' if problems else 'PASS'}  KiCad design rules: {len(problems)} error(s) or open connection(s)")
    if not run("JLCPCB files", [*PYTHON, "fab.py"], folder):
        return False
    checked = run_all([("design intent", [*PYTHON, "checks.py"]),
                       ("gerbers against the netlist", [*PYTHON, "gerber_check.py"]),
                       ("gerbers, second parser", [*PYTHON, "gerber_crosscheck.py"]),
                       ("fault injection", [*PYTHON, "gerber_faults.py"])], folder)
    changed = differences(HERE, folder)
    print(f"{'FAIL' if changed else 'PASS'}  same files as committed, dates aside {changed or ''}")
    return checked and not problems and not changed


def main():
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary) / "pcb"
        shutil.copytree(HERE, folder, ignore=IGNORED)
        sys.exit(0 if verify(folder) else 1)


if __name__ == "__main__":
    main()
