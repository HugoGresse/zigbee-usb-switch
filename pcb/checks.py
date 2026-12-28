# SPDX-License-Identifier: MIT
"""Design-intent checks on out/parts.json (the circuit as built by circuit.py).

Generic ERC cannot judge these because the LCSC symbols carry no pin types.
Exit code 1 when any check fails.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

PARTS = json.loads((Path(__file__).parent / "out" / "parts.json").read_text())
NET_PINS = defaultdict(list)
for part in PARTS:
    for pin, net in part["pins"].items():
        NET_PINS[net].append(f"{part['ref']}.{pin}")

# Firmware build this board is wired for (tuya-zigbee-switch device_db.yaml, BOARD__ZIGBEE_ZTU_2).
FIRMWARE_CONFIG = "TUYA;DEV-ZTU2;LD7;SA0u;RC1;IB6;M;"
FIRMWARE_ROLE_NET = {"L": "LED_NET", "S": "BTN", "R": "SW_EN", "I": "LED_ON"}
# ZTU module pad for each TLSR8258 GPIO (ZTU datasheet, section 2.2).
ZTU_PAD = {"D3": "1", "D7": "2", "C0": "3", "SWS": "4", "B6": "5", "A0": "6", "A1": "7", "C2": "8", "C3": "9",
           "D2": "10", "B4": "11", "B5": "12", "GND": "13", "VCC": "14", "B1": "15", "B7": "16", "C4": "17",
           "RST": "18", "C1": "19", "D4": "20", "NC": "21", "EP": "22"}

failures = []


def check(condition, message):
    print(("PASS  " if condition else "FAIL  ") + message)
    if not condition:
        failures.append(message)


def by_lcsc(code):
    return [part for part in PARTS if part["lcsc"] == code]


def ref(name):
    return next(part for part in PARTS if part["ref"] == name)


def between(net_a, net_b, kind="Resistor"):
    return [part for part in PARTS if part["footprint"].split(":")[1].startswith("R_" if kind == "Resistor" else "C_")
            and sorted(part["pins"].values()) == sorted([net_a, net_b])]


def values(parts):
    return sorted(part["value"] for part in parts)


# ---------------------------------------------------------------- generic
singles = {net: pins for net, pins in NET_PINS.items() if len(pins) < 2}
check(not singles, f"no single-pad nets {singles or ''}")

# ---------------------------------------------------------------- input
j1, j2, j3 = ref("J1"), ref("J2"), ref("J3")
check(j1["pins"]["A9"] == j1["pins"]["B9"] == "VBUS_IN", "J1 (input) VBUS pads on VBUS_IN")
check(values(between("CC_IN1", "GND")) == ["5.1k"] and values(between("CC_IN2", "GND")) == ["5.1k"],
      "input CC1/CC2: one 5.1k Rd each (sink, 5 V only)")
fuse = ref("F1")
check(sorted(fuse["pins"].values()) == ["VBUS_IN", "VIN"], "fuse F1 between VBUS_IN and VIN")
check(sorted(NET_PINS["VBUS_IN"]) == sorted(["J1.A9", "J1.B9", "F1.1"]) or
      sorted(NET_PINS["VBUS_IN"]) == sorted(["J1.A9", "J1.B9", "F1.2"]),
      "VBUS_IN reaches the board only through the fuse")

tvs = {part["ref"]: part for part in by_lcsc("C193402")}
check(tvs["D1"]["pins"] == {"1": "VIN", "2": "GND"}, "D1 SMF5.0A cathode (pad 1) on VIN behind the fuse, anode GND")
check(tvs["D2"]["pins"] == {"1": "VOUT", "2": "GND"}, "D2 SMF5.0A cathode (pad 1) on VOUT, anode GND")
check(values(between("VIN", "VIN_DAMP")) == ["1R", "1R"] and values(between("VIN_DAMP", "GND", kind="Capacitor")) == ["22uF"] * 3,
      "input RC damper on VIN: 2 x 1R in parallel, then 3 x 22 uF (sim/run.py hot-plug)")
bulk_on_vin = [part["ref"] for part in between("VIN", "GND", kind="Capacitor") if part["value"] not in ("100nF", "1uF")]
check(not bulk_on_vin, f"no undamped bulk capacitor straight on VIN {bulk_on_vin or ''}")

# ---------------------------------------------------------------- load switch
u1 = ref("U1")
check(u1["lcsc"] == "C3001660" and u1["pins"] == {"1": "VOUT", "2": "GND", "4": "SW_EN", "5": "VIN"},
      "AP22811A (active-high EN): IN=VIN OUT=VOUT EN=SW_EN, FLG (open drain) left open")
check(values(between("SW_EN", "GND")) == ["100k"], "SW_EN pulled down 100k: output OFF until the firmware drives it")
vout_pads = sorted(NET_PINS["VOUT"])
allowed_vout = {"U1.1", "J2.A9", "J2.B9", "J3.1", "D2.1"}
rp = {f"{part['ref']}.{pin}" for part in between("CC_OUT1", "VOUT") + between("CC_OUT2", "VOUT")
      for pin, net in part["pins"].items() if net == "VOUT"}
others = [pad for pad in vout_pads if pad not in allowed_vout | rp and not pad.split(".")[0].startswith("C")]
check(not others, f"VOUT reaches only the switch output, both connectors, TVS, capacitors and the output Rp {others or ''}")
check(not set(NET_PINS["VIN"]) & {"J2.A9", "J2.B9", "J3.1"}, "no output VBUS pad on the unswitched VIN")

# ---------------------------------------------------------------- outputs
check(j2["pins"]["A9"] == j2["pins"]["B9"] == "VOUT", "J2 (USB-C out) VBUS pads on VOUT")
check(values(between("CC_OUT1", "VOUT")) == ["56k"] and values(between("CC_OUT2", "VOUT")) == ["56k"],
      "output CC1/CC2: one 56k Rp each to the switched VOUT (default USB power, no PD; off = unplugged)")
check(not between("CC_OUT1", "GND") and not between("CC_OUT2", "GND"), "no Rd on the output CC lines")
check(j3["pins"]["1"] == "VOUT" and j3["pins"]["4"] == "GND", "J3 (USB-A) VBUS on VOUT, GND on GND")
check(j3["pins"]["2"] == j3["pins"]["3"] == "USBA_DCP" and sorted(NET_PINS["USBA_DCP"]) == ["J3.2", "J3.3"],
      "USB-A D+ shorted to D- and to nothing else (BC1.2 DCP)")
check(all(part["pins"].get("7") == "GND" for part in (j1, j2)) and j3["pins"]["5"] == j3["pins"]["6"] == "GND",
      "connector shells on GND")

# ---------------------------------------------------------------- 3.3 V and module
u2 = ref("U2")
check(u2["pins"] == {"1": "GND", "2": "+3V3", "3": "VIN"}, "XC6206: Vin=VIN Vout=+3V3 (SOT-23 pad 3 = input)")
u3 = ref("U3")
module_nets = set(u3["pins"].values())
high = {"VBUS_IN", "VIN", "VOUT", "VIN_DAMP", "CC_IN1", "CC_IN2", "CC_OUT1", "CC_OUT2", "USBA_DCP"}
check(not module_nets & high, f"no 5 V net on a ZTU pad ({sorted(module_nets & high)})")
check(u3["pins"].get(ZTU_PAD["VCC"]) == "+3V3" and u3["pins"].get(ZTU_PAD["GND"]) == "GND", "ZTU VCC=+3V3, GND=GND")
check(ZTU_PAD["EP"] not in u3["pins"], "ZTU exposed pad soldered but on no net (datasheet does not name it)")
check(u3["pins"].get(ZTU_PAD["RST"]) == "RST" and values(between("RST", "+3V3")) == ["10k"], "ZTU RST pulled up 10k")

for entry in FIRMWARE_CONFIG.split(";")[2:]:
    if not entry or entry[0] not in FIRMWARE_ROLE_NET:
        continue
    gpio = entry[1:3]
    net = FIRMWARE_ROLE_NET[entry[0]]
    check(u3["pins"].get(ZTU_PAD[gpio]) == net, f"firmware config {entry}: GPIO {gpio} (pad {ZTU_PAD[gpio]}) is {net}")

# ---------------------------------------------------------------- button, LEDs, header
sw1 = ref("SW1")
check(sw1["pins"] == {"1": "BTN", "2": "BTN", "3": "GND", "4": "GND"}, "button: bridged pair A/B on BTN, C/D on GND")
check(values(between("BTN", "+3V3")) == ["10k"], "button net has a 10k pull-up (active low)")
for label in ("NET", "ON"):
    led = next(part for part in PARTS if part["value"] == f"LED_{label}")
    check(led["pins"] == {"1": f"LED_{label}_A", "2": "GND"}, f"LED_{label} anode (LCSC pad 1) to its resistor, cathode GND")
    check(values(between(f"LED_{label}", f"LED_{label}_A")) == ["1k"], f"LED_{label} driven from its GPIO through 1k")
check(ref("J4")["pins"] == {"1": "GND", "2": "+3V3", "3": "SWS", "4": "RST", "5": "UART_TX", "6": "UART_RX"},
      "programming header J4 (2x3, odd/even): 1 GND 2 3V3 3 SWS 4 RST 5 TX 6 RX")

# ---------------------------------------------------------------- footprints
polarized = [part for part in PARTS if part["lcsc"] in ("C193402", "C2286", "C3001660", "C5446", "C2897599")]
check(all(part["footprint"].startswith("zbusb:") for part in polarized), "polarized parts on LCSC land patterns")
check(all(part["lcsc"] for part in PARTS if part["ref"][0] in "RCDUF"), "every R/C/D/U/F has an LCSC number")

print(f"\n{len(PARTS)} parts, {len(NET_PINS)} nets, {len(failures)} failure(s)")
sys.exit(1 if failures else 0)
