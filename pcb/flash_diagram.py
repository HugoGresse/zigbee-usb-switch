"""Draws out/j4-flashing.png: where J4 is on the board and how to wire a USB-UART adapter to it.

Geometry (outline, every pad, J4 pin numbers and nets) is read from out/zbusb.kicad_pcb by
KiCad's own Python, so the picture follows the real layout. Run with the project venv:
    .venv/bin/python flash_diagram.py
"""

import json
import os
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Polygon, Rectangle

HERE = Path(__file__).parent
KICAD_APP = Path(os.environ.get("KICAD_APP", Path.home() / "Applications/KiCad/KiCad.app"))
KICAD_PYTHON = KICAD_APP / "Contents/Frameworks/Python.framework/Versions/3.9/bin/python3"
OUT = HERE / "out" / "j4-flashing.png"

DUMP = r"""
import json, pcbnew
b = pcbnew.LoadBoard("out/zbusb.kicad_pcb")
ox, oy = 100.0, 100.0
mm = pcbnew.ToMM
edges = []
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        s, e = d.GetStart(), d.GetEnd()
        edges.append([mm(s.x) - ox, mm(s.y) - oy, mm(e.x) - ox, mm(e.y) - oy])
pads, parts = [], {}
for f in b.GetFootprints():
    ref = f.GetReference()
    bb = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
    if bb.GetWidth() > 0:
        parts[ref] = [mm(bb.GetX()) - ox, mm(bb.GetY()) - oy, mm(bb.GetWidth()), mm(bb.GetHeight())]
    for p in f.Pads():
        if not p.IsOnLayer(pcbnew.F_Cu):
            continue
        q, s = p.GetPosition(), p.GetSize(pcbnew.F_Cu) if hasattr(p, "GetSize") else p.GetSize()
        pads.append({"ref": ref, "num": p.GetNumber(), "net": p.GetNetname(),
                     "x": mm(q.x) - ox, "y": mm(q.y) - oy, "w": mm(s.x), "h": mm(s.y),
                     "rot": p.GetOrientationDegrees(), "round": p.GetShape() == pcbnew.PAD_SHAPE_CIRCLE,
                     "square": ref == "J4" and p.GetNumber() == "1",
                     "drill": mm(p.GetDrillSize().x)})
print(json.dumps({"edges": edges, "pads": pads, "parts": parts}))
"""

BOARD, COPPER, SILK, TEXT = "#1f6b3a", "#d9a441", "#ffffff", "#1d1d1f"
# J4 pin -> (signal on the board, adapter pin, wire colour, wired for flashing?)
WIRING = {
    "1": ("GND", "GND", "#111111", True),
    "2": ("3V3", "3V3", "#d62828", False),
    "3": ("SWS", "TXD", "#2a9d8f", True),
    "4": ("RST", "RTS", "#3a86ff", True),
    "5": ("UART_TX", "RXD (optional)", "#9b5de5", None),
    "6": ("UART_RX", "-", "#888888", False),
}


def geometry():
    text = subprocess.run([str(KICAD_PYTHON), "-c", DUMP], cwd=HERE, capture_output=True, text=True, check=True)
    return json.loads(text.stdout.strip().splitlines()[-1])


def draw_pad(ax, pad, colour=COPPER, scale=1.0):
    w, h = pad["w"] * scale, pad["h"] * scale
    if pad["round"] and not pad["square"]:
        ax.add_patch(Circle((pad["x"], pad["y"]), w / 2, color=colour, zorder=3))
    else:
        rect = Rectangle((pad["x"] - w / 2, pad["y"] - h / 2), w, h, color=colour, zorder=3)
        if pad["rot"]:
            rect.set_transform(matplotlib.transforms.Affine2D().rotate_deg_around(pad["x"], pad["y"], -pad["rot"])
                               + ax.transData)
        ax.add_patch(rect)
    if pad["drill"]:
        ax.add_patch(Circle((pad["x"], pad["y"]), pad["drill"] / 2, color="#2b2b2b", zorder=4))


def board_view(ax, geo):
    ax.set_title("Top view (component side)", fontsize=12, color=TEXT, loc="left")
    # Board fill: outline from Edge.Cuts (straight segments, notch included)
    poly = outline(geo["edges"])
    ax.add_patch(Polygon(poly, closed=True, color=BOARD, zorder=1))
    for pad in geo["pads"]:
        draw_pad(ax, pad, "#f1c75b" if pad["ref"] == "J4" else COPPER)
    inside = {"U3": "ZTU module", "SW1": "button"}
    for ref, label in inside.items():
        x, y, w, h = geo["parts"][ref]
        ax.text(x + w / 2, y + h / 2 + (4 if ref == "SW1" else 0), label, ha="center", va="center", fontsize=8.5,
                color=SILK, zorder=6, fontweight="bold", bbox=dict(boxstyle="round,pad=0.25", fc="#00000066", ec="none"))
    outside = {"J1": ("USB-C IN\npower the board here", -1.0, "right"),
               "J2": ("USB-C OUT", 47.0, "left"), "J3": ("USB-A OUT", 47.0, "left")}
    for ref, (label, x, align) in outside.items():
        _, y, _, h = geo["parts"][ref]
        ax.text(x, y + h / 2, label, ha=align, va="center", fontsize=9, color=TEXT, fontweight="bold")
    ax.text(18, 2.6, "antenna notch", ha="center", va="center", fontsize=8, color=TEXT, style="italic")
    j4 = [p for p in geo["pads"] if p["ref"] == "J4"]
    xs, ys = [p["x"] for p in j4], [p["y"] for p in j4]
    ax.add_patch(FancyBboxPatch((min(xs) - 1.6, min(ys) - 1.6), max(xs) - min(xs) + 3.2, max(ys) - min(ys) + 3.2,
                                boxstyle="round,pad=0.2", fill=False, ec="#ff006e", lw=2.5, zorder=7))
    ax.annotate("J4\n(6 bare holes,\nsolder a 2x3 header)", xy=(max(xs) + 1.8, min(ys) - 1.0),
                xytext=(40, -6.5), fontsize=9, color="#ff006e", fontweight="bold", ha="center",
                arrowprops=dict(arrowstyle="->", color="#ff006e", lw=2), annotation_clip=False)
    ax.set_xlim(-17, 62)
    ax.set_ylim(33, -10)
    ax.set_aspect("equal")
    ax.axis("off")


def outline(edges):
    """Chains Edge.Cuts segments into one polygon."""
    remaining = [((round(a, 3), round(b, 3)), (round(c, 3), round(d, 3))) for a, b, c, d in edges]
    start, end = remaining.pop(0)
    points = [start, end]
    while remaining:
        for i, (a, b) in enumerate(remaining):
            if a == points[-1] or b == points[-1]:
                points.append(b if a == points[-1] else a)
                remaining.pop(i)
                break
        else:
            break
    return points


def zoom_view(ax, geo):
    ax.set_title("J4 close-up, same orientation: wiring to a 3.3 V USB-UART adapter", fontsize=12,
                 color=TEXT, loc="left")
    j4 = {p["num"]: p for p in geo["pads"] if p["ref"] == "J4"}
    x0, y0 = j4["1"]["x"], j4["1"]["y"]
    pitch = j4["3"]["y"] - y0
    ax.add_patch(Rectangle((x0 - 2.3, y0 - 2.3), pitch + 7.5, 2 * pitch + 4.6, color=BOARD, zorder=1))
    for num, pad in j4.items():
        draw_pad(ax, pad, "#f1c75b")
        ax.text(pad["x"], pad["y"], num, ha="center", va="center", fontsize=9, color="white", fontweight="bold",
                zorder=6)
        if pad["x"] != x0:  # right column: name beside the pad, away from the wires
            ax.text(pad["x"] + 1.1, pad["y"], WIRING[num][0], ha="left", va="center", fontsize=8, color=SILK,
                    zorder=6)
    ax.text(x0 - 2.0, y0 - 1.6, "pin 1 = square pad, nearest the top edge", fontsize=7.5, color=SILK, zorder=6)

    # Adapter on the left; each wire runs straight along its own row (RTS between rows 1 and 2).
    ax_x = x0 - 12
    rows = [("1", y0), ("4", y0 + pitch / 2), ("3", y0 + pitch), ("5", y0 + 2 * pitch), ("2", y0 + 2.6 * pitch)]
    ax.add_patch(FancyBboxPatch((ax_x - 4.2, y0 - 1.3), 4.8, 2.6 * pitch + 2.6, boxstyle="round,pad=0.3",
                                fc="#e9ecef", ec="#495057", lw=1.5, zorder=2))
    ax.text(ax_x - 1.8, y0 - 2.0, "USB-UART adapter\n(jumper on 3.3 V)", ha="center", va="bottom", fontsize=9,
            color=TEXT, fontweight="bold")
    for num, py in rows:
        signal, adapter_pin, colour, wired = WIRING[num]
        ax.add_patch(Circle((ax_x, py), 0.35, color="#495057", zorder=3))
        ax.text(ax_x - 0.6, py, adapter_pin, ha="right", va="center", fontsize=8, color=TEXT, zorder=4)
        if wired is False:
            ax.text(ax_x + 0.7, py, "leave unconnected", ha="left", va="center", fontsize=7.5, color=colour,
                    style="italic")
            continue
        pad = j4[num]
        path = [(ax_x, py), (pad["x"], py), (pad["x"], pad["y"])]
        xs, ys = zip(*path)
        ax.plot(xs, ys, "-" if wired else "--", color=colour, lw=3, zorder=5, solid_capstyle="round")
        ax.text(ax_x + 1.0, py - 0.25, f"to pin {num}  {signal}", ha="left", va="bottom", fontsize=7.5,
                color=colour, fontweight="bold")

    notes = [
        "1. Solder a 2x3 2.54 mm header in J4 (or hold pins in the holes).",
        "2. Adapter at 3.3 V logic. Wire: GND to 1, TXD to 3 (SWS), RTS to 4 (RST).",
        "3. Power the board from its USB-C IN. Leave adapter 3V3 off pin 2.",
        "4. Flash with pvvx's web flasher at 1 500 000 baud, then unplug.",
        "Optional: adapter RXD on pin 5 to read firmware logs.",
    ]
    ax.text(ax_x - 4.5, y0 + 3 * pitch + 1.2, "\n".join(notes), ha="left", va="top", fontsize=8.5, color=TEXT,
            linespacing=1.6)
    ax.set_xlim(ax_x - 5, x0 + pitch + 6)
    ax.set_ylim(y0 + 3 * pitch + 9, y0 - 4.5)
    ax.set_aspect("equal")
    ax.axis("off")


def main():
    geo = geometry()
    fig, (left, right) = plt.subplots(1, 2, figsize=(15, 6.8), gridspec_kw={"width_ratios": [1.25, 1]})
    fig.patch.set_facecolor("white")
    board_view(left, geo)
    zoom_view(right, geo)
    fig.suptitle("Zigbee USB switch rev A: J4 flashing header", fontsize=14, fontweight="bold", color=TEXT,
                 x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(OUT, dpi=160)
    print(f"wrote {OUT.relative_to(HERE)}")


if __name__ == "__main__":
    main()
