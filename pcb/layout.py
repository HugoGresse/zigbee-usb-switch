"""Builds the placed (not yet routed) board from out/parts.json.

Runs inside KiCad's Python (it needs `pcbnew`):
  ~/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3 layout.py

Board: 46 x 30.5 mm, 2 layers, every part on the front. USB-C input on the left
edge, USB-C and USB-A outputs on the right edge, the ZTU module in the middle with
its PCB antenna over a 21.8 x 5.3 mm notch in the top edge (no board, so no copper,
under the antenna and 3 mm either side of it); no front tracks or vias under the
module body (its bottom carries an exposed pad and an exposed copper arc).
"""

import json
import os
import shutil
from pathlib import Path

import pcbnew

HERE = Path(__file__).parent
SHARE = Path(os.environ.get("KICAD_SHARE", Path.home() / "Applications/KiCad/KiCad.app/Contents/SharedSupport"))
PARTS = json.loads((HERE / "out" / "parts.json").read_text())
OUT = HERE / "out" / "zbusb_placed.kicad_pcb"

WIDTH, HEIGHT = 46.0, 30.5
ORIGIN = (100.0, 100.0)
EDGE_MARGIN = 0.4
EDGE_KEEPOUT = 0.3  # no tracks or vias this close to the board edge
PART_GAP = 0.3
TOOLING_HOLES = ("H1", "H2", "H3")
TOOLING_KEEPOUT = 1.0  # half-width of the copper-free square around each tooling hole

MODULE = "U3"
MODULE_AT = (18.0, 13.0)        # footprint origin; its outline spans y -12.95 .. +7.34 around it
ANTENNA_BOTTOM = -7.97           # module-local y where the antenna area ends (datasheet: 4.93 mm deep)
ANTENNA_SIDE_CLEARANCE = 3.0
MODULE_BODY_KEEPOUT = (-6.2, -12.9, 6.2, 4.4)  # module-local, inside its pad rows

# Hand-placed parts: (x, y, rotation, mode). "origin" places the footprint origin,
# otherwise the footprint's bounding-box centre lands on (x, y).
# Receptacle footprints open towards local +y: 270 turns the mouth to -x, 90 to +x.
ANCHORS = {
    MODULE: (*MODULE_AT, 0, "origin"),
    "J1": (4.75, 22.0, 270, "origin"),     # USB-C in, mouth flush with the left edge
    "J2": (41.25, 7.7, 90, "origin"),      # USB-C out, mouth flush with the right edge, top
    "J3": (33.4, 21.5, 90, "origin"),      # USB-A out, mouth flush with the right edge, bottom
    "J4": (33.0, 7.6, 0, "center"),        # 2x3 programming header between module and USB-C out
    "SW1": (4.2, 9.6, 0, "center"),        # button, left column next to the module's A0 pad
    "F1": (10.6, 28.9, 0, "origin"),       # fuse at the start of the VIN bus (pads at x 9.15 / 12.05)
    "D1": (14.3, 27.27, 90, "origin"),     # input TVS: cathode pad on the VIN bus, anode up into the GND pour
    # Every VIN consumer sits with its VIN pad on the bus (Freerouting will not T-join locked copper).
    "R3": (16.5, 28.075, 90, "origin"),    # damper resistors: pad 1 on the bus, pad 2 (VIN_DAMP) up
    "R4": (18.4, 28.075, 90, "origin"),
    "U2": (21.5, 27.66, 90, "origin"),     # regulator: Vin pad on the bus, outputs up towards the module
    "C7": (23.9, 28.42, 90, "origin"),     # regulator input cap
    "C4": (27.18, 27.0, 0, "origin"),      # load switch input cap, on the bus's vertical leg
    "U1": (28.0, 24.05, 90, "origin"),     # load switch: OUT pad in line with the USB-A VBUS pad (y = 25.0)
    "H1": (1.5, 1.5, 0, "center"),         # JLCPCB tooling holes
    "H2": (1.5, 29.0, 0, "center"),
    "H3": (44.5, 1.5, 0, "center"),
}


def mm(value):
    return pcbnew.FromMM(value)


def board_point(x, y):
    return pcbnew.VECTOR2I(mm(ORIGIN[0] + x), mm(ORIGIN[1] + y))


def footprint_library(name):
    lib, footprint = name.split(":")
    folder = HERE / "lib" / "zbusb.pretty" if lib == "zbusb" else SHARE / "footprints" / f"{lib}.pretty"
    return str(folder), footprint


def bbox_mm(footprint):
    box = footprint.GetBoundingBox(False)
    return (pcbnew.ToMM(box.GetX()) - ORIGIN[0], pcbnew.ToMM(box.GetY()) - ORIGIN[1],
            pcbnew.ToMM(box.GetRight()) - ORIGIN[0], pcbnew.ToMM(box.GetBottom()) - ORIGIN[1])


def place(footprint, x, y, rotation, mode):
    footprint.SetOrientationDegrees(rotation)
    footprint.SetPosition(board_point(x, y))
    if mode == "origin":
        return
    x0, y0, x1, y1 = bbox_mm(footprint)
    footprint.SetPosition(board_point(x + x - (x0 + x1) / 2, y + y - (y0 + y1) / 2))


def overlaps(box, others):
    x0, y0, x1, y1 = box
    return any(not (x1 + PART_GAP <= a0 or a1 + PART_GAP <= x0 or y1 + PART_GAP <= b0 or b1 + PART_GAP <= y0)
               for a0, b0, a1, b1 in others)


def inside_board(box):
    x0, y0, x1, y1 = box
    return x0 >= EDGE_MARGIN and y0 >= EDGE_MARGIN and x1 <= WIDTH - EDGE_MARGIN and y1 <= HEIGHT - EDGE_MARGIN


def antenna_area():
    x, y = MODULE_AT
    return (x - 7.9 - ANTENNA_SIDE_CLEARANCE, 0.0, x + 7.9 + ANTENNA_SIDE_CLEARANCE, y + ANTENNA_BOTTOM)


def auto_place(footprint, anchor_box, taken):
    """Nearest free spot around the anchor (spiral over a 0.25 mm grid, both orientations)."""
    cx, cy = (anchor_box[0] + anchor_box[2]) / 2, (anchor_box[1] + anchor_box[3]) / 2
    for steps in range(0, 160):
        candidates = [(cx + dx * 0.25, cy + dy * 0.25) for dx in range(-steps, steps + 1)
                      for dy in range(-steps, steps + 1) if max(abs(dx), abs(dy)) == steps]
        candidates.sort(key=lambda point: (point[0] - cx) ** 2 + (point[1] - cy) ** 2)
        for x, y in candidates:
            for rotation in (0, 90):
                place(footprint, x, y, rotation, "center")
                box = bbox_mm(footprint)
                if inside_board(box) and not overlaps(box, taken):
                    return box
    raise RuntimeError(f"no room for {footprint.GetReference()}")


NOTCH_DEPTH = 5.3  # board cut-out under the antenna (ZTU datasheet 5.2: antenna over no board); pads start at 5.7


def add_outline(board):
    """Rectangle with a notch under the module's antenna, 3 mm wider than the module on each side."""
    x0, _, x1, _ = antenna_area()
    corners = [(0, 0), (x0, 0), (x0, NOTCH_DEPTH), (x1, NOTCH_DEPTH), (x1, 0), (WIDTH, 0), (WIDTH, HEIGHT), (0, HEIGHT)]
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1]):
        segment = pcbnew.PCB_SHAPE(board)
        segment.SetShape(pcbnew.SHAPE_T_SEGMENT)
        segment.SetStart(board_point(x0, y0))
        segment.SetEnd(board_point(x1, y1))
        segment.SetLayer(pcbnew.Edge_Cuts)
        segment.SetWidth(mm(0.1))
        board.Add(segment)


def add_zone(board, layer, rect, net=None, keepout=False, no_fill=True, connection=pcbnew.ZONE_CONNECTION_THERMAL,
             name=None):
    zone = pcbnew.ZONE(board)
    zone.SetLayer(layer)
    outline = zone.Outline()
    outline.NewOutline()
    x0, y0, x1, y1 = rect
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        outline.Append(mm(ORIGIN[0] + x), mm(ORIGIN[1] + y))
    if name:
        zone.SetZoneName(name)
    if keepout:
        zone.SetIsRuleArea(True)
        zone.SetDoNotAllowZoneFills(no_fill)
        zone.SetDoNotAllowTracks(True)
        zone.SetDoNotAllowVias(True)
        zone.SetDoNotAllowPads(False)
        zone.SetDoNotAllowFootprints(False)
    else:
        zone.SetNetCode(net.GetNetCode())
        zone.SetMinThickness(mm(0.25))
        zone.SetLocalClearance(mm(0.25))
        zone.SetThermalReliefGap(mm(0.3))
        zone.SetThermalReliefSpokeWidth(mm(0.5))
        zone.SetPadConnection(connection)
        zone.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(zone)
    return zone


# Power path, routed here and locked before Freerouting so it stays short, 0.8 mm wide
# (2 A, ~+10 C on 1 oz outer copper) and free of small vias. Board mm; (net, layer, [points]).
#   VBUS_IN: both USB-C input VBUS pads -> a rail at x = 9.4 -> fuse pad 1
#   VIN:     fuse pad 2 -> a bus along the bottom edge (y = 28.9) -> up to U1 IN; the TVS sits on it
#   VOUT:    U1 OUT -> USB-A VBUS on the front, a via, down the back under the USB-A body
#            (nothing there on B.Cu) up to two vias beside the USB-C output's VBUS pads
#   GND:     the front pour cannot reach between the module's 1.8 mm-pitch bottom fingers, so
#            its GND pad (13, board x 21.6) gets a stub down to a via into the back plane
POWER_WIDTH = 0.8
PRE_ROUTES = [
    ("VBUS_IN", "F", [(6.78, 20.5), (9.4, 20.5), (9.4, 28.6)]),        # J1.B9 -> rail -> F1.1
    ("VBUS_IN", "F", [(6.78, 23.5), (9.4, 23.5)]),                     # J1.A9 -> rail
    ("VIN", "F", [(12.05, 28.9), (26.7, 28.9), (26.7, 25.0)]),         # F1.2 -> bus -> U1.5 (IN)
    ("VOUT", "F", [(29.3, 25.0), (33.6, 25.0), (34.6, 26.0)]),         # U1.1 -> J3.1 -> via
    ("VOUT", "B", [(34.6, 26.0), (37.6, 26.0), (37.6, 6.2)]),          # under the USB-A body
    ("VOUT", "F", [(37.6, 6.2), (39.22, 6.2)]),                        # via -> J2.A9
    ("VOUT", "F", [(37.6, 9.2), (39.22, 9.2)]),                        # via -> J2.B9
    ("GND", "F", [(21.6, 21.2), (21.6, 22.95)]),                       # U3.13 -> via
]
PRE_VIAS = [("VOUT", 34.6, 26.0), ("VOUT", 37.6, 6.2), ("VOUT", 37.6, 9.2), ("GND", 21.6, 22.95)]
PRE_VIA, PRE_DRILL = 0.8, 0.4
# Front-side room the locked copper needs: no auto-placed part there.
PRE_KEEP = [(36.9, 5.5, 38.4, 9.9), (20.8, 22.2, 22.4, 23.7),
            (6.3, 20.0, 9.9, 24.0), (8.9, 20.0, 9.9, 28.3),
            (11.6, 28.4, 27.2, 29.4), (26.2, 24.4, 27.2, 29.4)]


def add_pre_routes(board, nets):
    for net, layer, points in PRE_ROUTES:
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(board_point(x0, y0))
            track.SetEnd(board_point(x1, y1))
            track.SetWidth(mm(POWER_WIDTH))
            track.SetLayer(pcbnew.F_Cu if layer == "F" else pcbnew.B_Cu)
            track.SetNet(nets[net])
            track.SetLocked(True)
            board.Add(track)
    for net, x, y in PRE_VIAS:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(board_point(x, y))
        via.SetWidth(mm(PRE_VIA))
        via.SetDrill(mm(PRE_DRILL))
        via.SetNet(nets[net])
        via.SetLocked(True)
        board.Add(via)


def configure_rules(board):
    """JLCPCB 2-layer standard capability with margin (their minimum is 0.127 mm track/space)."""
    settings = board.GetDesignSettings()
    board.SetCopperLayerCount(2)
    settings.SetCopperLayerCount(2)
    settings.m_TrackMinWidth = mm(0.127)
    settings.m_MinClearance = mm(0.127)
    settings.m_ViasMinSize = mm(0.6)
    settings.m_MinThroughDrill = mm(0.3)
    settings.m_CopperEdgeClearance = mm(0.3)


def main():
    board = pcbnew.CreateEmptyBoard()
    configure_rules(board)
    nets = {}
    for part in PARTS:
        for net_name in part["pins"].values():
            if net_name not in nets:
                nets[net_name] = pcbnew.NETINFO_ITEM(board, net_name)
                board.Add(nets[net_name])

    footprints = {}
    for part in PARTS:
        library, name = footprint_library(part["footprint"])
        footprint = pcbnew.FootprintLoad(library, name)
        if footprint is None:
            raise RuntimeError(f"footprint {part['footprint']} not found for {part['ref']}")
        footprint.SetReference(part["ref"])
        footprint.SetValue(part["value"])
        if part["lcsc"]:
            footprint.SetField("LCSC", part["lcsc"])
        pad_numbers = {pad.GetNumber() for pad in footprint.Pads()}
        missing = set(part["pins"]) - pad_numbers
        if missing:
            raise RuntimeError(f"{part['ref']}: pins {missing} have no pad in {part['footprint']}")
        for pad in footprint.Pads():
            net_name = part["pins"].get(pad.GetNumber())
            if net_name:
                pad.SetNet(nets[net_name])
        board.Add(footprint)
        footprints[part["ref"]] = footprint

    # The antenna area is reserved first: nothing may be auto-placed into it.
    taken = [antenna_area(), *PRE_KEEP]
    boxes = {}
    for ref, (x, y, rotation, mode) in ANCHORS.items():
        place(footprints[ref], x, y, rotation, mode)
        box = bbox_mm(footprints[ref])
        clashes = [other for other, other_box in boxes.items() if overlaps(box, [other_box])]
        if clashes:
            raise SystemExit(f"anchor {ref} {tuple(round(v, 2) for v in box)} overlaps {[(c, tuple(round(v, 2) for v in boxes[c])) for c in clashes]}: move it in ANCHORS")
        if not inside_board(box) and ref not in ("J1", "J2", "J3", MODULE):
            raise SystemExit(f"anchor {ref} leaves the board: {box}")
        boxes[ref] = box
        taken.append(box)

    unplaced = []

    def area(part):
        x0, y0, x1, y1 = bbox_mm(footprints[part["ref"]])
        return (x1 - x0) * (y1 - y0)

    for part in sorted(PARTS, key=lambda part: -area(part)):
        if part["ref"] in ANCHORS:
            continue
        anchor = part["near"] or MODULE
        try:
            box = auto_place(footprints[part["ref"]], boxes[anchor], taken)
        except RuntimeError:
            unplaced.append(part["ref"])
            place(footprints[part["ref"]], WIDTH + 4 + 4 * (len(unplaced) % 6), 4 * (len(unplaced) // 6), 0, "center")
            continue
        boxes[part["ref"]] = box
        taken.append(box)

    add_outline(board)
    add_pre_routes(board, nets)
    # Pours come after routing (route.py). Rule areas now: board edge, tooling holes,
    # antenna (all layers, no fill either) and the front under the module body.
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        for edge in ((-1, -1, WIDTH + 1, EDGE_KEEPOUT), (-1, HEIGHT - EDGE_KEEPOUT, WIDTH + 1, HEIGHT + 1),
                     (-1, -1, EDGE_KEEPOUT, HEIGHT + 1), (WIDTH - EDGE_KEEPOUT, -1, WIDTH + 1, HEIGHT + 1)):
            add_zone(board, layer, edge, keepout=True)
        for ref in TOOLING_HOLES:
            x, y = ANCHORS[ref][:2]
            add_zone(board, layer, (x - TOOLING_KEEPOUT, y - TOOLING_KEEPOUT, x + TOOLING_KEEPOUT, y + TOOLING_KEEPOUT),
                     keepout=True)
        add_zone(board, layer, (*antenna_area()[:2], antenna_area()[2], antenna_area()[3]), keepout=True,
                 name="antenna")
    mx, my = MODULE_AT
    x0, y0, x1, y1 = MODULE_BODY_KEEPOUT
    add_zone(board, pcbnew.F_Cu, (mx + x0, my + y0, mx + x1, my + y1), keepout=True, name="module body")

    pcbnew.SaveBoard(str(OUT), board)
    for suffix in (".kicad_pro", ".kicad_dru"):
        shutil.copy(HERE / "rules" / f"zbusb{suffix}", OUT.with_suffix(suffix))
    for ref in ("J1", "J2", "J3", MODULE):
        print(ref, "bbox", tuple(round(v, 2) for v in bbox_mm(footprints[ref])))
    if unplaced:
        raise SystemExit(f"no room on the board for {unplaced} (parked beside it in {OUT.name})")
    print(f"placed {len(footprints)} footprints -> {OUT}")


if __name__ == "__main__":
    main()
