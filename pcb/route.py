"""Auto-routes the placed board with Freerouting and writes the final board.

Runs inside KiCad's Python (needs `pcbnew`). Freerouting needs Java 25+:
  FREEROUTING_JAVA=/opt/homebrew/opt/openjdk/bin/java <kicad python> route.py

Power nets (VBUS_IN, VIN, VIN_DAMP, VOUT) route at 0.8 mm (Power net class in
rules/zbusb.kicad_pro); GND is poured on both layers afterwards.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pcbnew

from layout import HEIGHT, WIDTH, add_zone

HERE = Path(__file__).parent
OUT = HERE / "out"
PLACED = OUT / "zbusb_placed.kicad_pcb"
FINAL = OUT / "zbusb.kicad_pcb"
JAVA = os.environ.get("FREEROUTING_JAVA", "/opt/homebrew/opt/openjdk/bin/java")
FREEROUTING = os.environ.get("FREEROUTING_JAR", str(Path.home() / ".local/share/freerouting/freerouting.jar"))
PASSES = os.environ.get("FREEROUTING_PASSES", "40")

# Front silkscreen: only the two LED words (references are hidden: JLCPCB places from the CPL).
# Everything else goes on the back, where nothing is assembled.
FRONT_TEXT = [("NET", 4.2, 3.6, 0.8), ("ON", 4.2, 15.2, 0.8)]           # LED1 / LED2 (board mm)
BACK_TEXT = [("ZIGBEE USB SWITCH rev A", 23.0, 12.5, 1.0),
             ("5 V only - 2 A max - no USB-PD", 23.0, 14.3, 0.7),
             ("IN: the lone USB-C   OUT: USB-C + USB-A", 23.0, 15.8, 0.7),
             ("button: toggle, press repeatedly = pair   LEDs: NET, ON", 23.0, 17.3, 0.7),
             ("J4: 1 GND 2 3V3 3 SWS 4 RST 5 TX 6 RX", 23.0, 18.8, 0.7),
             ("flash: adapter TX -> SWS, RTS -> RST", 23.0, 20.3, 0.7)]


def tidy_silkscreen(board):
    for footprint in board.GetFootprints():
        footprint.Reference().SetVisible(False)
        footprint.Value().SetVisible(False)
        for field in footprint.GetFields():
            if field.GetName() == "LCSC":
                field.SetVisible(False)
    for text, x, y, size in FRONT_TEXT:
        add_text(board, text, x, y, size, pcbnew.F_SilkS)
    for text, x, y, size in BACK_TEXT:
        add_text(board, text, x, y, size, pcbnew.B_SilkS)


def add_text(board, text, x, y, size, layer):
    item = pcbnew.PCB_TEXT(board)
    item.SetText(text)
    item.SetPosition(pcbnew.VECTOR2I(pcbnew.FromMM(100 + x), pcbnew.FromMM(100 + y)))
    item.SetLayer(layer)
    item.SetMirrored(layer == pcbnew.B_SilkS)
    item.SetTextSize(pcbnew.VECTOR2I(pcbnew.FromMM(size), pcbnew.FromMM(size)))
    item.SetTextThickness(pcbnew.FromMM(0.15 if size >= 1 else 0.12))
    board.Add(item)


POWER_NETS = {"VBUS_IN", "VIN", "VIN_DAMP", "VOUT"}


def fix_vias(board):
    """KiCad's session import gives the Power class's 0.4 mm drill to every power-net via, even
    where Freerouting used its 0.6 mm padstack (0.1 mm ring): those get the 0.3 mm drill of that
    padstack back (enlarging them instead would break clearances). Freerouting also leaves vias
    that reach a single layer: drop those, then any track stub left touching nothing."""
    def ends(item):
        return {(item.GetStart().x, item.GetStart().y), (item.GetEnd().x, item.GetEnd().y)}

    for via in [item for item in board.GetTracks() if item.GetClass() == "PCB_VIA"]:
        small = via.GetWidth(pcbnew.F_Cu) < pcbnew.FromMM(0.8)
        via.SetDrill(pcbnew.FromMM(0.3 if small else 0.4))  # explicit: an unset drill becomes the class's on save
        if small and via.GetNetname() in POWER_NETS:
            print(f"small power via on {via.GetNetname()} at "
                  f"({pcbnew.ToMM(via.GetPosition().x) - 100:.2f}, {pcbnew.ToMM(via.GetPosition().y) - 100:.2f})")
    while True:
        # Decide first, remove afterwards: a removed item's SWIG wrapper must not be touched again.
        tracks = [item for item in board.GetTracks() if item.GetClass() == "PCB_TRACK"]
        vias = [item for item in board.GetTracks() if item.GetClass() == "PCB_VIA"]
        pads = [pad for footprint in board.GetFootprints() for pad in footprint.Pads()]
        doomed = []
        for via in vias:
            at = (via.GetPosition().x, via.GetPosition().y)
            layers = {track.GetLayer() for track in tracks if at in ends(track) and track.GetNetCode() == via.GetNetCode()}
            if len(layers) < 2 and not via.IsLocked() and via.GetNetname() != "GND":
                doomed.append(via)
        live_vias = [via for via in vias if via not in doomed]
        for track in tracks:
            if track.IsLocked():
                continue
            for x, y in ends(track):
                point = pcbnew.VECTOR2I(x, y)
                touching = (any(other is not track and other.GetLayer() == track.GetLayer()
                                and other.GetNetCode() == track.GetNetCode() and other.HitTest(point)
                                for other in tracks)
                            or any((via.GetPosition().x, via.GetPosition().y) == (x, y) for via in live_vias)
                            or any(pad.IsOnLayer(track.GetLayer()) and pad.HitTest(point) for pad in pads))
                if not touching:
                    doomed.append(track)
                    break
        if not doomed:
            return
        for item in doomed:
            board.Delete(item)


def pour_ground(board):
    """GND on both layers over the whole board (rule areas keep it off the antenna, the module body front)."""
    ground = board.FindNet("GND")
    outline = (0.3, 0.3, WIDTH - 0.3, HEIGHT - 0.3)
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        add_zone(board, layer, outline, net=ground, connection=pcbnew.ZONE_CONNECTION_FULL)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.BuildConnectivity()
    return board.GetConnectivity().GetUnconnectedCount(True)


def autoroute(passes):
    """Routes a fresh copy of the placed board; returns it with its unrouted connection count."""
    board = pcbnew.LoadBoard(str(PLACED))
    dsn, ses = OUT / "zbusb.dsn", OUT / "zbusb.ses"
    if not pcbnew.ExportSpecctraDSN(board, str(dsn)):
        raise RuntimeError("DSN export failed")
    subprocess.run([JAVA, "-jar", FREEROUTING, "-de", str(dsn), "-do", str(ses), "-mp", str(passes),
                    "--gui.enabled=false"], check=True, capture_output=True)
    if not pcbnew.ImportSpecctraSES(board, str(ses)):
        raise RuntimeError("SES import failed")
    fix_vias(board)
    return board, pour_ground(board)


def main():
    for attempt, passes in enumerate((int(PASSES), 80, 120, 160), start=1):
        board, left = autoroute(passes)
        print(f"attempt {attempt} ({passes} passes): {left} connection(s) open after the GND pours")
        if left == 0:
            break
    else:
        raise SystemExit("routing incomplete after every attempt")
    tidy_silkscreen(board)
    pcbnew.SaveBoard(str(FINAL), board)
    for suffix in (".kicad_pro", ".kicad_dru"):
        shutil.copy(HERE / "rules" / f"zbusb{suffix}", FINAL.with_suffix(suffix))
    tracks = [item for item in board.GetTracks() if item.GetClass() == "PCB_TRACK"]
    vias = [item for item in board.GetTracks() if item.GetClass() == "PCB_VIA"]
    print(f"routed: {len(tracks)} track segments, {len(vias)} vias -> {FINAL}")


if __name__ == "__main__":
    main()
