# SPDX-License-Identifier: MIT
"""Independent check of the JLCPCB files: reads only out/fab (gerbers + drills), never the KiCad board.

pygerber rasterises each layer, gerbonara reads the drills, scipy labels the copper. The
copper actually drawn in the gerbers, joined layer to layer through the plated holes,
must reproduce the intended netlist (IPC-D-356 export) with no short and no open, and
meet JLCPCB's 2-layer limits. Also checks pads have paste and mask openings, NPTH holes
are copper-free, the antenna area carries no copper, and writes out/gerber-check.png.
Exit code 1 when any check fails. GERBER_DIR points it at another set (fault injection).
"""

import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import numpy as np
from gerbonara import ExcellonFile
from PIL import Image
from pygerber.common.rgba import RGBA
from pygerber.gerberx3.api.v2 import ColorScheme, GerberFile, PixelFormatEnum
from scipy import ndimage

from kicad_paths import kicad_cli

HERE = Path(__file__).parent
GERBERS = Path(os.environ.get("GERBER_DIR", HERE / "out" / "fab" / "gerbers"))
BOARD = HERE / "out" / "zbusb.kicad_pcb"
CLI = kicad_cli()
DPMM = 100  # 10 um per pixel
CANVAS = (98.0, -132.5, 148.0, -98.0)  # gerber coordinates (mm): x0, y0, x1, y1 with margin
COPPER = ["F_Cu", "B_Cu"]
EXT = {"F_Cu": "gtl", "B_Cu": "gbl", "F_Paste": "gtp", "F_Mask": "gts", "B_Mask": "gbs",
       "Edge_Cuts": "gm1"}
MIN_CLEARANCE = 0.117  # JLCPCB 2-layer minimum spacing 0.127 mm, minus 1 px raster tolerance
MIN_TRACK = 0.117      # JLCPCB 2-layer minimum track 0.127 mm, minus 1 px raster tolerance
WIDTH, HEIGHT = 46.0, 30.5
ANTENNA = (7.1, 0.0, 28.9, 5.3)  # board mm (x0, y0, x1, y1): the notch under the ZTU antenna, 3 mm either side
BLACK, WHITE = RGBA.from_rgba(0, 0, 0, 255), RGBA.from_rgba(255, 255, 255, 255)
SCHEME = ColorScheme(background_color=BLACK, clear_color=BLACK, solid_color=WHITE, clear_region_color=BLACK,
                     solid_region_color=WHITE, debug_1_color=WHITE, debug_2_color=WHITE)

failures = []


def check(condition, message):
    print(("PASS  " if condition else "FAIL  ") + message)
    if not condition:
        failures.append(message)


def pixel(x, y):
    return int(round((CANVAS[3] - y) * DPMM)), int(round((x - CANVAS[0]) * DPMM))


def raster(layer):
    """The layer as a boolean image on the common canvas (row 0 = top of the board)."""
    parsed = GerberFile.from_file(GERBERS / f"zbusb-{layer}.{EXT[layer]}").parse()
    info = parsed.get_info()
    with tempfile.NamedTemporaryFile(suffix=".png") as handle:
        parsed.render_raster(handle.name, color_scheme=SCHEME, dpmm=DPMM, pixel_format=PixelFormatEnum.RGB)
        image = np.asarray(Image.open(handle.name).convert("L")) > 127
    canvas = np.zeros((int((CANVAS[3] - CANVAS[1]) * DPMM), int((CANVAS[2] - CANVAS[0]) * DPMM)), bool)
    row, col = pixel(float(info.min_x_mm), float(info.max_y_mm))
    height, width = image.shape
    canvas[row:row + height, col:col + width] = image[:canvas.shape[0] - row, :canvas.shape[1] - col]
    return canvas


def drills(name):
    """(x, y, diameter, x_end, y_end) per hole; slots have an end point."""
    holes = []
    for obj in ExcellonFile.open(GERBERS / f"zbusb-{name}.drl").objects:
        diameter = obj.aperture.diameter
        if type(obj).__name__ == "Line":
            holes.append((obj.x1, obj.y1, diameter, obj.x2, obj.y2))
        else:
            holes.append((obj.x, obj.y, diameter, obj.x, obj.y))
    return holes


def ipc_netlist():
    """Intended pads from KiCad's IPC-D-356 export: (net, ref-pin, x, y, access, drill)."""
    with tempfile.NamedTemporaryFile(suffix=".d356") as handle:
        subprocess.run([str(CLI), "pcb", "export", "ipcd356", "-o", handle.name, str(BOARD)], check=True,
                       capture_output=True)
        lines = Path(handle.name).read_text().splitlines()
    points = []
    for line in lines:
        match = re.match(r"^(3[16]7|327)(.{14}).{3}(.{6}).(.{4})(.*?)X([+-]\d+)Y([+-]\d+)", line)
        if not match:
            continue
        kind, net, ref, pin, rest = (field.strip() for field in match.groups()[:5])
        drill = re.search(r"D(\d{4})", rest)
        access = re.search(r"A(\d\d)X[+-]", line).group(1)  # anchored: pin names like A12 look the same
        points.append({"net": net, "pad": f"{ref}-{pin}" if pin else ref, "x": int(match.group(6)) * 0.00254,
                       "y": int(match.group(7)) * 0.00254, "access": access, "npth": kind == "367",
                       "drill": int(drill.group(1)) * 0.00254 if drill else 0.0})
    return points


class Union:
    def __init__(self):
        self.parent = {}

    def find(self, item):
        self.parent.setdefault(item, item)
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def join(self, a, b):
        self.parent[self.find(a)] = self.find(b)


def disk(mask, x, y, radius):
    row, col = pixel(x, y)
    r = int(radius * DPMM)
    rr, cc = np.ogrid[-r:r + 1, -r:r + 1]
    window = mask[row - r:row + r + 1, col - r:col + r + 1]
    return window[(rr * rr + cc * cc) <= r * r]


def main():
    copper = {layer: raster(layer) for layer in COPPER}
    labels = {layer: ndimage.label(copper[layer], structure=np.ones((3, 3)))[0] for layer in COPPER}
    pth, npth = drills("PTH"), drills("NPTH")
    points = ipc_netlist()
    print(f"{len(points)} netlist pads, {len(pth)} plated / {len(npth)} unplated holes, raster {1000 // DPMM} um/px")

    # Plated holes join the copper of every layer they pass through.
    union = Union()
    for x, y, _diameter, x2, y2 in pth:
        hits = []
        for (px, py) in ((x, y), (x2, y2), ((x + x2) / 2, (y + y2) / 2)):
            row, col = pixel(px, py)
            for layer in COPPER:
                if labels[layer][row, col]:
                    hits.append((layer, labels[layer][row, col]))
        for a, b in zip(hits, hits[1:]):
            union.join(a, b)

    # Every netlist pad must sit on copper of its layer(s); a net is one component, nets never share one.
    net_roots = defaultdict(set)
    root_nets = defaultdict(set)
    missing = []
    for point in points:
        if point["npth"]:
            continue
        layers = ["F_Cu"] if point["access"] == "01" else ["B_Cu"] if point["access"] == "02" else COPPER
        for layer in layers:
            row, col = pixel(point["x"], point["y"])
            label = labels[layer][row, col]
            if not label:
                missing.append(f"{point['pad']} on {layer}")
                continue
            if point["net"] == "N/C":
                continue
            root = union.find((layer, label))
            net_roots[point["net"]].add(root)
            root_nets[root].add(point["net"])
    check(not missing, f"every pad is drawn in the copper gerbers {missing[:6] or ''}")

    # The board's netlist is the circuit's (SKiDL parts.json), pad for pad. IPC-D-356 keeps 6 reference
    # and 4 pin characters.
    circuit = {f"{part['ref'][:6]}-{pin[:4]}": net for part in json.loads((HERE / "out" / "parts.json").read_text())
               for pin, net in part["pins"].items()}
    mismatched = sorted({f"{p['pad']}: board {p['net']} / circuit {circuit.get(p['pad'], 'N/C')}" for p in points
                         if not p["npth"] and not p["pad"].startswith("VIA")
                         and p["net"] != circuit.get(p["pad"], "N/C")})
    check(not mismatched, f"board nets match the circuit for every pad {mismatched[:6] or ''}")
    opens = {net: len(roots) for net, roots in net_roots.items() if len(roots) > 1}
    check(not opens, f"no open: each of {len(net_roots)} nets is one piece of copper {opens or ''}")
    shorts = [sorted(nets) for nets in root_nets.values() if len(nets) > 1]
    check(not shorts, f"no short between nets {shorts or ''}")

    # Antenna: no copper at all under the module's PCB antenna or beside it.
    x0, y0, x1, y1 = ANTENNA
    r0, c0 = pixel(100 + x0 + 0.05, -(100 + y0 + 0.35))  # skip the 0.3 mm edge band and 1 px of rounding
    r1, c1 = pixel(100 + x1 - 0.05, -(100 + y1))
    dirty_antenna = {layer: int(copper[layer][r0:r1, c0:c1].sum()) for layer in COPPER}
    check(not any(dirty_antenna.values()), f"antenna area copper-free on both layers {dirty_antenna}")

    # Spacing between different nets, and narrowest copper, per layer.
    root_of = {}
    for layer in COPPER:
        count = labels[layer].max()
        root_of[layer] = np.array([0] + [hash(union.find((layer, i))) for i in range(1, count + 1)], dtype=np.int64)
    for layer in COPPER:
        owner = root_of[layer][labels[layer]]
        distance, (rows, cols) = ndimage.distance_transform_edt(~copper[layer], return_indices=True)
        nearest = owner[rows, cols]
        boundary = np.zeros_like(copper[layer])
        boundary[:, 1:] |= nearest[:, 1:] != nearest[:, :-1]
        boundary[1:, :] |= nearest[1:, :] != nearest[:-1, :]
        boundary &= ~copper[layer]
        gap = 2 * distance[boundary].min() / DPMM if boundary.any() else 99
        inside = ndimage.distance_transform_edt(copper[layer])
        ridge = (inside >= ndimage.maximum_filter(inside, size=3)) & copper[layer] & (inside > 1)
        width = 2 * inside[ridge].min() / DPMM if ridge.any() else 99
        check(gap >= MIN_CLEARANCE, f"{layer}: smallest gap between nets {gap:.3f} mm (JLCPCB min 0.127)")
        check(width >= MIN_TRACK, f"{layer}: narrowest copper {width:.3f} mm (JLCPCB min 0.127)")

    # Plated holes have a copper ring on both outer layers; unplated holes have no copper at all.
    thin = []
    for x, y, diameter, x2, y2 in pth:
        if (x, y) != (x2, y2):
            continue
        for layer in ("F_Cu", "B_Cu"):
            ring = disk(copper[layer], x, y, diameter / 2 + 0.08)
            if ring.mean() < 0.999:
                thin.append(f"{diameter:.2f} mm hole at ({x - 100:.1f}, {-y - 100:.1f}) on {layer}")
    check(not thin, f"every plated hole has a >= 0.08 mm annular ring on both sides {thin[:4] or ''}")
    dirty = [f"({x - 100:.1f}, {-y - 100:.1f})" for x, y, d, x2, y2 in npth
             if any(disk(copper[layer], x, y, d / 2 + 0.1).any() for layer in COPPER)]
    check(not dirty, f"unplated holes keep 0.1 mm clear of copper on all layers {dirty or ''}")
    tooling = [h for h in npth if abs(h[2] - 1.152) < 1e-3]
    check(len(tooling) == 3, f"3 JLCPCB tooling holes (1.152 mm NPTH), found {len(tooling)}")

    # Assembly: every top SMD pad has paste and a mask opening; through-hole pads open on both sides.
    paste, mask_top, mask_bottom = raster("F_Paste"), raster("F_Mask"), raster("B_Mask")
    no_paste, no_mask = [], []
    for point in points:
        row, col = pixel(point["x"], point["y"])
        if point["npth"] or point["pad"].startswith("VIA"):
            continue
        if point["access"] == "01":
            if not paste[row, col]:
                no_paste.append(point["pad"])
            if not mask_top[row, col]:
                no_mask.append(point["pad"])
        elif not (mask_top[row, col] and mask_bottom[row, col]):
            no_mask.append(point["pad"])
    check(not no_paste, f"every top SMD pad has solder paste {no_paste[:6] or ''}")
    check(not no_mask, f"every pad has a solder mask opening {no_mask[:6] or ''}")

    # Board outline (bounding box; the antenna notch is checked by the copper-free test above).
    edge = raster("Edge_Cuts")
    rows, cols = np.nonzero(edge)
    size = ((cols.max() - cols.min()) / DPMM, (rows.max() - rows.min()) / DPMM)
    check(abs(size[0] - WIDTH) < 0.2 and abs(size[1] - HEIGHT) < 0.2, f"outline {size[0]:.2f} x {size[1]:.2f} mm")

    if "GERBER_DIR" not in os.environ:
        save_preview(copper, edge)

    print(f"\n{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


def save_preview(copper, edge):
    preview = np.zeros(copper["F_Cu"].shape + (3,), np.uint8)
    preview[copper["B_Cu"]] = (40, 70, 160)
    preview[copper["F_Cu"]] = (200, 60, 40)
    preview[edge] = (230, 230, 230)
    Image.fromarray(preview).resize((preview.shape[1] // 4, preview.shape[0] // 4)).save(HERE / "out" / "gerber-check.png")


if __name__ == "__main__":
    main()
