"""JLCPCB order files from out/zbusb.kicad_pcb: gerbers + drill zip, BOM and CPL.

Every part with an LCSC number is factory-assembled; the programming header (J4)
and the holes are not. Parts use LCSC land patterns (or symmetric passives), so
CPL rotations are the board rotations unchanged: check them in JLCPCB's preview.
"""

import csv
import json
import os
import shutil
import subprocess
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE / "out"
FAB = OUT / "fab"
BOARD = OUT / "zbusb.kicad_pcb"
CLI = os.environ.get("KICAD_CLI", str(Path.home() / "Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"))
# BOM comments for parts that share an LCSC number but not a value.
COMMENTS = {"C456012": "USB-C 6P receptacle", "C2286": "LED red 0603", "C193402": "SMF5.0A TVS"}
LAYERS = "F.Cu,B.Cu,F.Paste,B.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"


def kicad(*args):
    subprocess.run([CLI, *args], check=True, capture_output=True)


def gerbers():
    folder = FAB / "gerbers"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    kicad("pcb", "export", "gerbers", "--layers", LAYERS, "--subtract-soldermask", "-o", str(folder), str(BOARD))
    # Separate PTH / NPTH files: in one merged file JLCPCB may plate the tooling and peg holes.
    kicad("pcb", "export", "drill", "--format", "excellon", "--drill-origin", "absolute", "--excellon-units", "mm",
          "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", "-o", str(folder) + "/", str(BOARD))
    archive = shutil.make_archive(str(FAB / "zbusb-rev-a-gerbers"), "zip", folder)
    return Path(archive)


def placements():
    positions = FAB / "positions.csv"
    kicad("pcb", "export", "pos", "--format", "csv", "--units", "mm", "--side", "front", "-o", str(positions), str(BOARD))
    with positions.open() as handle:
        return {row["Ref"]: row for row in csv.DictReader(handle)}


def bom_and_cpl(parts, positions):
    assembled = [part for part in parts if part["lcsc"]]
    groups = defaultdict(list)
    names = {}
    for part in assembled:
        key = (part["footprint"].split(":")[1], part["lcsc"])
        names.setdefault(key, COMMENTS.get(part["lcsc"], part["value"]))
        groups[key].append(part["ref"])
    with (FAB / "zbusb-rev-a-bom.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Comment", "Designator", "Footprint", "LCSC Part #"])
        for (footprint, lcsc), refs in sorted(groups.items(), key=lambda item: item[1][0]):
            writer.writerow([names[(footprint, lcsc)], ",".join(sorted(refs)), footprint, lcsc])
    with (FAB / "zbusb-rev-a-cpl.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for part in assembled:
            row = positions[part["ref"]]
            writer.writerow([part["ref"], f"{float(row['PosX']):.3f}mm", f"{float(row['PosY']):.3f}mm", "Top",
                             f"{float(row['Rot']) % 360:.0f}"])
    return len(assembled), len(groups)


def main():
    FAB.mkdir(parents=True, exist_ok=True)
    parts = json.loads((OUT / "parts.json").read_text())
    archive = gerbers()
    placed, lines = bom_and_cpl(parts, placements())
    print(f"{archive.name}, BOM {lines} lines / {placed} placed parts, CPL written in {FAB}")


if __name__ == "__main__":
    main()
