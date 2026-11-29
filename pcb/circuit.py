"""Zigbee USB switch rev A: the circuit, as code.

USB-C in (5 V sink) -> 3 A fuse -> VIN -> AP22811A load switch (2.2 A minimum
current limit, reverse-current blocking, output discharge) -> VOUT on a USB-C
receptacle (5 V source, default-power Rp) and a USB-A receptacle (BC1.2 DCP:
D+ shorted to D-). Power only: no data lines reach either output.

A Tuya ZTU Zigbee module (Telink TLSR8258), reflashed with the open
tuya-zigbee-switch firmware, drives the load switch enable. Its pinout matches
that firmware's "ZTU dev board 2" build (`TUYA;DEV-ZTU2;LD7;SA0u;RC1;IB6;M;`):
network LED on D7, button on A0, output ("relay") on C1, output-state LED on B6.

Run with the project venv: `.venv/bin/python circuit.py` -> ERC,
`out/zbusb.net` (KiCad netlist) and `out/parts.json` (layout input).
"""

import json
import os
from pathlib import Path

from skidl import ERC, KICAD9, Net, Part, generate_netlist, lib_search_paths, set_default_tool

HERE = Path(__file__).parent
KICAD_SHARE = Path(os.environ.get("KICAD_SHARE", Path.home() / "Applications/KiCad/KiCad.app/Contents/SharedSupport"))
OUT = HERE / "out"

set_default_tool(KICAD9)
lib_search_paths[KICAD9] += [str(KICAD_SHARE / "symbols"), str(HERE / "lib")]

R0402 = "Resistor_SMD:R_0402_1005Metric"
R0603 = "Resistor_SMD:R_0603_1608Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"

# JLCPCB basic (or preferred) part numbers for the generic passives.
RESISTOR_LCSC = {"1k": (R0402, "C11702"), "5.1k": (R0402, "C25905"), "10k": (R0402, "C25744"),
                 "56k": (R0402, "C25796"), "100k": (R0402, "C25741"), "1R": (R0603, "C22936")}
C0805 = "Capacitor_SMD:C_0805_2012Metric"
CAPACITOR_LCSC = {"100nF": (C0402, "C1525"), "1uF": (C0402, "C52923"),
                  "10uF/25V": (C0603, "C96446"),   # 0603 25 V: ~5 uF left at 5 V bias
                  "22uF/25V": (C0805, "C45783")}   # 0805 25 V: ~12 uF left at 5 V bias

# Layout hint: the part each passive should sit next to (consumed by layout.py).
NEAR = {}


def near(part, anchor):
    if anchor is not None:
        NEAR[part] = anchor
    return part


def resistor(value, a, b, anchor=None):
    footprint, lcsc = RESISTOR_LCSC[value]
    part = Part("Device", "R", value=value, footprint=footprint)
    part.fields["LCSC"] = lcsc
    part[1] += a
    part[2] += b
    return near(part, anchor)


def capacitor(value, a, b=None, anchor=None):
    footprint, lcsc = CAPACITOR_LCSC[value]
    part = Part("Device", "C", value=value.split("/")[0], footprint=footprint)
    part.fields["LCSC"] = lcsc
    part[1] += a
    part[2] += b if b is not None else gnd
    return near(part, anchor)


def lcsc_part(name, lcsc, **kwargs):
    part = Part("zbusb", name, **kwargs)
    part.fields["LCSC"] = lcsc
    return part


def led(drive, anchor, label):
    """Red 0603 LED, active high from a module GPIO through 1k (~1.4 mA). LCSC pad 1 = anode."""
    anode = Net(f"LED_{label}_A")
    resistor("1k", drive, anode, anchor)
    part = lcsc_part("KT-0603R", "C2286", value=f"LED_{label}")
    part["A"] += anode
    part["K"] += gnd
    return near(part, anchor)


# ---------------------------------------------------------------- nets
gnd = Net("GND")
vbus_in = Net("VBUS_IN")    # USB-C input VBUS, before the fuse
vin = Net("VIN")            # fused 5 V: load switch, regulator, TVS
vout = Net("VOUT")          # switched 5 V to both outputs
v3v3 = Net("+3V3")
sw_en = Net("SW_EN")        # ZTU C1 -> load switch enable (high = output on)
button = Net("BTN")
led_net, led_on = Net("LED_NET"), Net("LED_ON")
sws, rst = Net("SWS"), Net("RST")
uart_tx, uart_rx = Net("UART_TX"), Net("UART_RX")

# ---------------------------------------------------------------- input: USB-C sink, 5 V only
j_in = lcsc_part("TYPE-C6P", "C456012", ref="J1", value="USB-C IN")
j_in["A12", "B12", "EH"] += gnd
j_in["A9", "B9"] += vbus_in
cc_in1, cc_in2 = Net("CC_IN1"), Net("CC_IN2")
j_in["A5"] += cc_in1
j_in["B5"] += cc_in2
resistor("5.1k", cc_in1, gnd, j_in)  # Rd: the source supplies plain 5 V, never PD
resistor("5.1k", cc_in2, gnd, j_in)

# A short or an over-voltage source that makes the TVS conduct blows the fuse; the
# load switch limits the outputs on its own, so the fuse only sees board faults.
fuse = lcsc_part("0466003.NRHF", "C14165", ref="F1", value="3A fast")
fuse[1] += vbus_in
fuse[2] += vin
near(fuse, j_in)
tvs_in = lcsc_part("SMF5.0A_C193402", "C193402", ref="D1", value="SMF5.0A")
tvs_in["C"] += vin
tvs_in["A"] += gnd
near(tvs_in, fuse)

# Hot-plug: the cable's inductance rings with the input capacitors. With a plain
# 10 uF ceramic VIN overshoots to ~7.4 V, past the 6 V absolute maximum of U1
# (sim/run.py). So VIN keeps only the small decoupling ceramics at U1/U2, and the
# bulk (3 x 22 uF, ~36 uF at 5 V bias) sits behind 0.5 ohm (two basic 1 ohm in
# parallel), close to the cable's characteristic impedance: worst case 5.7 V.
damp = Net("VIN_DAMP")
resistor("1R", vin, damp, fuse)
resistor("1R", vin, damp, fuse)
for _ in range(3):
    capacitor("22uF/25V", damp, anchor=fuse)

# ---------------------------------------------------------------- load switch
switch = lcsc_part("AP22811AW5-7", "C3001660", ref="U1", value="AP22811A")
switch["IN"] += vin
switch["OUT"] += vout
switch["GND"] += gnd
switch["EN/~{EN}"] += sw_en
# FLG (open drain, over-current / over-temperature) is left open: the firmware has no use
# for it and the pad is boxed in between the VOUT rail and the USB-A connector.
capacitor("100nF", vin, anchor=switch)
resistor("100k", sw_en, gnd, switch)       # output OFF until the firmware drives C1 high

# ---------------------------------------------------------------- outputs
j_c = lcsc_part("TYPE-C6P", "C456012", ref="J2", value="USB-C OUT")
j_c["A12", "B12", "EH"] += gnd
j_c["A9", "B9"] += vout
cc_out1, cc_out2 = Net("CC_OUT1"), Net("CC_OUT2")
j_c["A5"] += cc_out1
j_c["B5"] += cc_out2
# Rp (default USB power, 5 V only, no PD) pulled to the switched VOUT: while the output
# is off the port shows no Rp at all, i.e. it looks unplugged to the device.
resistor("56k", cc_out1, vout, j_c)
resistor("56k", cc_out2, vout, j_c)

j_a = lcsc_part("BX-TYPE-A-MWT4P", "C18077687", ref="J3", value="USB-A OUT")
j_a["VCC"] += vout
j_a["GND", "5", "6"] += gnd
dcp = Net("USBA_DCP")  # BC1.2 dedicated charging port: D+ shorted to D-
j_a["D+", "D-"] += dcp

capacitor("10uF/25V", vout, anchor=j_c)
capacitor("10uF/25V", vout, anchor=j_a)
tvs_out = lcsc_part("SMF5.0A_C193402", "C193402", ref="D2", value="SMF5.0A")
tvs_out["C"] += vout
tvs_out["A"] += gnd
near(tvs_out, j_a)

# ---------------------------------------------------------------- 3.3 V
ldo = lcsc_part("XC6206P332MR", "C5446", ref="U2", value="XC6206 3.3V")
ldo["Vin"] += vin
ldo["Vout"] += v3v3
ldo["GND"] += gnd
capacitor("1uF", vin, anchor=ldo)
capacitor("1uF", v3v3, anchor=ldo)

# ---------------------------------------------------------------- Zigbee module (Tuya ZTU, TLSR8258)
# The bottom exposed pad (EP) is not named by the datasheet: it gets a solder pad on no net.
ztu = lcsc_part("ZTU_C2897599", "C2897599", ref="U3", value="ZTU")
ztu["VCC"] += v3v3
ztu["GND"] += gnd
ztu["C1"] += sw_en
ztu["A0"] += button
ztu["D7"] += led_net
ztu["B6"] += led_on
ztu["SWS"] += sws
ztu["RST"] += rst
ztu["B1"] += uart_tx
ztu["B7"] += uart_rx
capacitor("10uF/25V", v3v3, anchor=ldo)   # U2 sits next to the module's VCC pad
capacitor("100nF", v3v3, anchor=ldo)

key = lcsc_part("TS-1187A-B-A-B", "C318884", ref="SW1", value="BUTTON")
key["A", "B"] += button  # A/B and C/D are the internally bridged pairs
key["C", "D"] += gnd
resistor("10k", button, v3v3, key)

led(led_net, key, "NET")
led(led_on, key, "ON")

# Flashing / debug header (hand-fitted, not assembled): pvvx USB-COM flasher wiring is
# adapter TX -> SWS, RTS -> RST; B1/B7 carry the firmware's UART log.
prog = Part("Connector_Generic", "Conn_02x03_Odd_Even", ref="J4", value="PROG",
            footprint="Connector_PinHeader_2.54mm:PinHeader_2x03_P2.54mm_Vertical")
for pin, net in zip(range(1, 7), (gnd, v3v3, sws, rst, uart_tx, uart_rx)):
    prog[pin] += net
resistor("10k", rst, v3v3, prog)

# JLCPCB tooling holes for Economic assembly (1.152 mm NPTH, ordered as "Added by Customer").
for _ in range(3):
    Part("Mechanical", "MountingHole", value="TOOLING", footprint="zbusb:JLC_ToolingHole_1.152mm")


def export_parts(path):
    import builtins

    parts = []
    for part in builtins.default_circuit.parts:
        pins = {pin.num: pin.net.name for pin in part.pins if pin.net is not None}
        parts.append({"ref": part.ref, "value": str(part.value), "footprint": part.footprint,
                      "lcsc": part.fields.get("LCSC", ""), "pins": pins,
                      "near": NEAR[part].ref if part in NEAR else None})
    path.write_text(json.dumps(parts, indent=1))


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    ERC()
    generate_netlist(file_=str(OUT / "zbusb.net"))
    export_parts(OUT / "parts.json")
