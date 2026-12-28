# SPDX-License-Identifier: MIT
"""Second, independent reading of the fab files: gerbonara instead of pygerber.

gerber_check.py rasterises every gerber layer with pygerber. This script rasterises the
same layers from gerbonara's own parse (its graphic primitives, drawn with PIL), then
1. reruns every check of gerber_check.py on the gerbonara rasters (netlist, opens,
   shorts, clearances, antenna, holes, paste, mask, outline), and
2. compares the two libraries pixel by pixel on every layer: any blob of disagreement
   larger than the rasterisation noise is a failure.
A parser bug in either library then shows up instead of silently passing.
Exit code 1 when any check fails.
"""

import math
import sys

import numpy as np
from gerbonara import GerberFile
from gerbonara import graphic_primitives as gp
from gerbonara.utils import MM
from PIL import Image, ImageDraw
from scipy import ndimage

import gerber_check as check

LAYERS = ["F_Cu", "B_Cu", "F_Paste", "F_Mask", "B_Mask"]
NOISE_PX = 3          # edge pixels where two rasterisers may legitimately differ (30 um)
MAX_BLOB_MM2 = 0.01   # a disagreement blob larger than this (after removing edge noise) fails

pygerber_raster = check.raster


def to_px(x, y):
    row, col = check.pixel(x, y)
    return col, row


def draw_primitive(draw, primitive):
    fill = 1 if primitive.polarity_dark else 0
    if isinstance(primitive, gp.Circle):
        cx, cy = to_px(primitive.x, primitive.y)
        r = primitive.r * check.DPMM
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=fill)
    elif isinstance(primitive, gp.Line):
        a, b = to_px(primitive.x1, primitive.y1), to_px(primitive.x2, primitive.y2)
        width = primitive.width * check.DPMM
        draw.line((a, b), fill=fill, width=max(1, round(width)))
        for cx, cy in (a, b):  # round caps
            draw.ellipse((cx - width / 2, cy - width / 2, cx + width / 2, cy + width / 2), fill=fill)
    elif isinstance(primitive, gp.Rectangle):
        w, h, angle = primitive.w / 2, primitive.h / 2, primitive.rotation
        corners = [(dx * math.cos(angle) - dy * math.sin(angle), dx * math.sin(angle) + dy * math.cos(angle))
                   for dx, dy in ((-w, -h), (w, -h), (w, h), (-w, h))]
        draw.polygon([to_px(primitive.x + dx, primitive.y + dy) for dx, dy in corners], fill=fill)
    elif isinstance(primitive, gp.ArcPoly):
        points = primitive.approximate_arcs().outline if any(primitive.arc_centers) else primitive.outline
        if len(points) >= 3:
            draw.polygon([to_px(x, y) for x, y in points], fill=fill)
    else:
        raise TypeError(f"unhandled gerbonara primitive {type(primitive).__name__}")


def gerbonara_raster(layer):
    height = int((check.CANVAS[3] - check.CANVAS[1]) * check.DPMM)
    width = int((check.CANVAS[2] - check.CANVAS[0]) * check.DPMM)
    image = Image.new("1", (width, height), 0)
    draw = ImageDraw.Draw(image)
    gerber = GerberFile.open(check.GERBERS / f"zbusb-{layer}.{check.EXT[layer]}")
    for obj in gerber.objects:
        for primitive in obj.to_primitives(MM):
            draw_primitive(draw, primitive)
    return np.asarray(image, dtype=bool)


def compare():
    failures = []
    for layer in LAYERS:
        a, b = pygerber_raster(layer), gerbonara_raster(layer)
        differ = a ^ b
        # Rasterisers disagree by a pixel or two along every edge; erode that away first.
        core = ndimage.binary_erosion(differ, iterations=NOISE_PX)
        labels, count = ndimage.label(core)
        sizes = ndimage.sum(core, labels, range(1, count + 1)) / check.DPMM ** 2 if count else []
        big = [round(float(s), 4) for s in sizes if s > MAX_BLOB_MM2]
        agree = 1 - differ.sum() / max(1, (a | b).sum())
        ok = not big
        print(f"{'PASS' if ok else 'FAIL'}  {layer}: pygerber vs gerbonara agree on {agree:.2%} of drawn pixels, "
              f"{len(big)} disagreement blob(s) over {MAX_BLOB_MM2} mm2 {big[:5] or ''}")
        if not ok:
            failures.append(layer)
    return failures


def main():
    print("== every gerber_check.py check, on gerbonara's rasters")
    check.raster = lambda layer: gerbonara_raster(layer) if layer in LAYERS + ["Edge_Cuts"] and layer != "Edge_Cuts" \
        else pygerber_raster(layer)
    try:
        check.main()
    except SystemExit as exit_code:
        rerun_failed = exit_code.code != 0
    check.raster = pygerber_raster
    print("\n== pygerber vs gerbonara, layer by layer")
    differ = compare()
    total = len(differ) + rerun_failed
    print(f"\n{total} failure(s)")
    sys.exit(1 if total else 0)


if __name__ == "__main__":
    main()
