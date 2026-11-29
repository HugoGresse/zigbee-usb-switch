# Zigbee USB switch: board rev A

Inline USB power switch: plug a charger into the USB-C input, the device into the
USB-C or USB-A output, and switch the output on and off from Zigbee2MQTT / Home
Assistant. Solid state (no relay), a Zigbee router, about 45 mW idle.

| | |
| --- | --- |
| Size | **46 × 30.5 mm**, 2 layers, 1.6 mm; all assembled parts on the front |
| Input | USB-C receptacle, 5 V sink (5.1 kΩ Rd on CC1/CC2), power only |
| Outputs | USB-C receptacle (5 V source, 56 kΩ Rp = default USB power) **and** USB-A receptacle (D+ shorted to D− = BC1.2 charging port), switched together, power only |
| Power | **5 V only, no USB-PD** pass-through; **2 A** total across both outputs |
| Switch | AP22811A load switch: 50 mΩ, current limit 2.2–3.2 A, short-circuit fold-back 0.3 A, reverse-current blocking, output discharge; off until the firmware turns it on |
| Zigbee | Tuya **ZTU** module (Telink TLSR8258), reflashed with the open [tuya-zigbee-switch](https://github.com/romasku/tuya-zigbee-switch) firmware, **router** |
| UI | one button (toggle; press repeatedly to pair), red LEDs NET (pairing) and ON (output state) |
| Protection | 3 A fast fuse, SMF5.0A TVS on the input and on the output, hot-plug RC damper |
| Antenna | module PCB antenna over a 21.8 × 5.3 mm notch in the board edge (no board under it) |
| Flashing | 2×3 header J4 (not assembled): GND, 3V3, SWS, RST, TX, RX |

| Front | Back |
| --- | --- |
| ![Front](out/render-top.png) | ![Back](out/render-back.png) |

## Block diagram

```mermaid
flowchart LR
    cin["USB-C in<br/>5.1k Rd x2"] -->|VBUS_IN| fuse["3 A fuse"] -->|VIN| tvs1["TVS SMF5.0A"]
    fuse -->|VIN| damp["0.5 Ω + 3x22 µF<br/>hot-plug damper"]
    fuse -->|VIN| sw["AP22811A<br/>load switch"]
    fuse -->|VIN| ldo["XC6206 3.3 V"] --> ztu["Tuya ZTU<br/>TLSR8258"]
    ztu -->|"C1: SW_EN<br/>(100k pull-down)"| sw
    sw -->|VOUT| cout["USB-C out<br/>56k Rp to VOUT"]
    sw -->|VOUT| aout["USB-A out<br/>D+ = D-"]
    sw -->|VOUT| tvs2["TVS SMF5.0A"]
    btn["button"] -->|A0| ztu
    ztu -->|D7| led1["LED NET"]
    ztu -->|B6| led2["LED ON"]
    hdr["J4 header"] ---|"SWS, RST, TX, RX"| ztu
```

Design choices worth knowing:

- **Rp on VOUT, not on VIN**: with the output off, the USB-C port shows no Rp, so a
  device sees it as unplugged rather than "attached but no power".
- **Hot-plug damper**: a plain 10 µF ceramic on VIN rings to 7.6 V when a cable is
  plugged in (simulated), past the load switch's 6 V absolute maximum. VIN keeps
  only the 1 µF / 100 nF at the ICs; the bulk sits behind 0.5 Ω, close to the
  cable's characteristic impedance.
- **FLG left open**: the switch's fault flag is not wired; the firmware has no use for it.
- **Exposed pad**: the ZTU's bottom pad is soldered but on no net (the datasheet
  does not name it); no front tracks or vias run under the module body.

## ZTU pin map (= firmware config string)

The board is wired like the firmware's existing **ZTU dev board 2** build
(`device_db.yaml`: `BOARD__ZIGBEE_ZTU_2`), so its prebuilt router image runs as is:
`TUYA;DEV-ZTU2;LD7;SA0u;RC1;IB6;M;`

| ZTU pad | GPIO | Net | Config entry |
| --- | --- | --- | --- |
| 2 | D7 | LED NET (1 kΩ, active high) | `LD7`: network LED |
| 6 | A0 | button to GND (10 kΩ pull-up) | `SA0u`: switch input, pull-up |
| 19 | C1 | load switch enable (100 kΩ pull-down) | `RC1`: "relay", on when high |
| 5 | B6 | LED ON (1 kΩ, active high) | `IB6`: indicator, follows the output |
| 4 | SWS | J4.3 | flashing |
| 18 | RST | J4.4, 10 kΩ pull-up | flashing |
| 15 / 16 | B1 / B7 | J4.5 / J4.6 | UART TX / RX (log) |

`checks.py` parses that config string and checks every entry against the netlist.

## Firmware plan

Not written here: the board reuses the open
[romasku/tuya-zigbee-switch](https://github.com/romasku/tuya-zigbee-switch) firmware
(Telink Zigbee SDK, 700+ stars, active in 2026-11). It already has:

- a prebuilt **router** image for this pinout: `bin/router/BOARD__ZIGBEE_ZTU_2/tlc_switch-1.1.3-*.bin`;
- **power-on behaviour** (on / off / previous / toggle): set it to *previous* to
  restore the last state after a power loss;
- a Zigbee2MQTT external converter (`zigbee2mqtt/converters/switch_custom.js`) and a
  ZHA quirk (`zha/switch_quirk.py`); the output is a standard On/Off cluster;
- OTA updates through Z2M / ZHA once flashed;
- pairing by pressing the button repeatedly (multi-press count configurable).

First flash (wired, once per board), per the firmware's `docs/flashing/telink.md`.
J4 is not assembled by JLCPCB: it is six bare holes between the ZTU and the USB-C
output, pin 1 on the square pad nearest the top edge.

![J4 wiring for flashing](out/j4-flashing.png)

No 3.3 V adapter at hand? [docs/flash-with-arduino.md](docs/flash-with-arduino.md)
covers an Arduino Nano/Uno as a TX-only bridge (divider, manual reset) and SWS
programmers on ESP32-C3 / RP2040 (researched, not tried on this board).


1. Fit a 2×3 2.54 mm header in J4 (or hold pogo pins / wires on it).
2. USB-UART adapter with RTS (FT232RL, CH340…), **set to 3.3 V**: GND → J4.1,
   adapter TX → J4.3 (SWS), RTS → J4.4 (RST). Power the board from its USB-C
   input and leave the adapter's 3V3 off J4.2: with both connected, the adapter
   would back-feed the LDO and fight the board's own 3.3 V.
3. pvvx's web flasher (`pvvx.github.io/ATC_MiThermometer/USBCOMFlashTx.html`):
   1 500 000 baud, *Erase All Flash*, then *Write to Flash* with the `.bin` above.
   This also wipes the Tuya firmware the module ships with.
4. Unplug the adapter; the NET LED blinks: pair it from Z2M / ZHA. In Z2M, install
   the external converter first.

If a custom pinout or behaviour is ever needed, add an entry to the firmware's
`device_db.yaml` (or change the config string from Z2M) rather than forking the code.

## What was verified

`./build.sh` reruns everything (about 70 s):

- **Electrical intent** (`checks.py`, 37 checks): CC resistors (Rd in, Rp out on
  VOUT, none crossed), fuse is the only way in, TVS polarities, damper topology and
  no bulk straight on VIN, load-switch pinning and enable pull-down, VOUT reaches only
  the switch output / connectors / TVS / caps / Rp, USB-A D+ = D−, no 5 V net on a ZTU
  pad, LED polarity on the LCSC land patterns, button contact pairs (from the LCSC
  symbol), header order, and the firmware config string against the netlist.
- **Power simulation** (`sim/run.py`, ngspice, 14 scenarios, behavioural models):
  hot-plug with thick 1 m / 2 m cables and a 5.5 V charger (VIN peak 5.16–5.56 V,
  limit 6 V; 7.59 V without the damper), plug-in with the output already on into
  2 A, 2 A steady state (VOUT 4.54 V from a 5.0 V charger through 100 mΩ of cable,
  switch 0.32 W, fuse 0.08 W), switching a 2 A device on (3V3 never dips) and off
  (no inductive spike), hard short (fold-back to 0.31 A, module keeps running),
  overload at the worst-case 3.2 A limit, back-feed from a charger on the output
  (input unplugged: nothing flows back; input powered: capped at 0.4 A), idle
  current **8.9 mA / 45 mW** at 5 V (router, output off).
- **Layout**: KiCad DRC with JLCPCB 2-layer rules: 0 errors, 0 unconnected
  (warnings: connector/module outline silkscreen at the board edge, LED polarity
  dots). The 2 A path is routed by the script, not the autorouter, and locked: 0.8 mm
  front copper from the USB-C pads through the fuse along the bottom edge to the
  switch and the USB-A, then 0.8 mm on the back to the USB-C output; every VIN part
  sits with its VIN pad on that bus. Only the damper node uses a 0.3 mm via.
- **Fab files, independently** (`gerber_check.py`, no KiCad: pygerber + gerbonara +
  scipy on the gerbers and drills sent to JLCPCB): copper connectivity through the
  plated holes reproduces the circuit's netlist pad for pad (no open, no short), no
  copper in the antenna notch area, smallest gap 0.18 mm and narrowest copper 0.18 mm
  (JLCPCB 0.127; exact values vary a little with each autorouting run), annular rings,
  copper-free NPTH and tooling holes, paste and mask on every pad, 46 × 30.5 mm outline.
- **Two gerber parsers** (`gerber_crosscheck.py`): pygerber rasterises the layers for
  `gerber_check.py`; gerbonara parses the same files again (its own primitives, drawn
  with PIL), every check above is rerun on that second reading, and the two are
  compared pixel by pixel on copper, paste and mask (97–99 % identical, no
  disagreement larger than 0.01 mm² once one-pixel edge noise is removed).
- **Fault injection** (`gerber_faults.py`): six faults (cut power tracks, VBUS bridged
  to CC, an undrilled via, missing paste, a lost tooling hole, a track under the
  antenna), each run through both parsers: 12 of 12 caught.
- **Parts**: every BOM line in JLCPCB stock on 2026-11-14; 19 lines, 6 extended types
  (ZTU, both connectors, AP22811A, fuse, TVS). The ZTU is the scarce one (128 in stock).

## Not verified: check before or after ordering

The simulation uses behavioural models and the board is unbuilt: rev A is a prototype.

1. **JLCPCB placement preview**: check every polarized part before paying: D1/D2
   (cathode = pad 1 on VIN/VOUT), both LEDs (anode = pad 1), U1 (AP22811A, pin 1 OUT
   towards the USB-A), U2 (XC6206), the ZTU (pin 1 top-left, antenna over the notch)
   and both USB-C receptacles (mouths flush with the left/right edges).
2. **Economic assembly**: not confirmed that JLCPCB accepts the ZTU module and the
   connectors (plated shell legs) under Economic rather than Standard PCBA; the quote
   page says so when the BOM is uploaded. The ZTU's JLCPCB listing is a
   "pre-programmed" module with an unknown Tuya image: it is wiped by the first flash.
3. **ZTU exposed pad**: soldered to an isolated pad. Harmless whatever its net is, but
   if the module needs it on GND for RF or heat, a wire or a rev B change is needed.
4. **Antenna / range**: untested. The USB connector shells sit 9–13 mm from the
   antenna and the J4 header pins ~4 mm (if fitted), closer than the module
   datasheet's 15 mm recommendation.
5. **USB-A contact rating**: the receptacle is catalogued at 1.5 A; 2 A through the
   USB-A alone exceeds that (common practice for chargers, but out of its rating).
6. **Thermal**: at 2 A the switch dissipates ~0.3 W in SOT-25 (estimated +50–60 °C on
   a small board, below its 140 °C shutdown); not measured.
7. **Not protected against a broken over-voltage charger**: a compliant USB-C source
   never gives a 5.1 kΩ-Rd sink more than 5 V (and there are no D+/D− lines for
   Quick Charge), but a faulty 9 V charger that cannot trip the 3 A fuse holds VIN
   near 7.3 V (simulated): U1 (6 V max) would likely die. An input OVP switch would be
   the rev B fix if that matters.
8. **Output voltage under full load** depends on the charger and cable: 4.54 V at
   2 A from a 5.0 V charger through a 100 mΩ cable (simulated). The board itself
   drops ~0.17 V at 2 A.
9. The firmware is the community project's; its behaviour on this board (LEDs,
   button, power-on behaviour, Z2M converter) is untested until a board exists.
10. Not CE / FCC tested as a product.

## Ordering at JLCPCB

1. Upload `out/fab/zbusb-rev-a-gerbers.zip`: **2 layers**, 1.6 mm, any colour, HASL
   lead-free. The notch under the antenna is part of the outline.
2. Enable **PCB Assembly** (Economic if offered, see above), top side, **Tooling
   holes: Added by Customer** (1.152 mm NPTH at (1.5, 1.5), (1.5, 29.0), (44.5, 1.5) mm),
   Confirm Parts Placement: Yes, then upload `out/fab/zbusb-rev-a-bom.csv` and
   `out/fab/zbusb-rev-a-cpl.csv`.
3. Check the placement preview (list above), confirm.
4. After delivery: fit the J4 header if wanted, flash (see Firmware plan).

## Regenerating

Needs KiCad 10 in `~/Applications/KiCad`, ngspice, Freerouting (Java 25+) in
`~/.local/share/freerouting/freerouting.jar`, and
`python3 -m venv .venv && .venv/bin/pip install skidl easyeda2kicad pygerber gerbonara scipy pillow`.

```bash
./build.sh
```

Freerouting is not deterministic: signal routing differs from run to run, the
locked power path does not; every run goes through the same DRC and gerber checks.

LCSC symbols/footprints were imported with
`SSL_CERT_FILE=<macOS root certs> .venv/bin/easyeda2kicad --symbol --footprint --lcsc_id=<C…> --output lib/zbusb`,
then two footprints were corrected by hand: the USB-C 6P shell slots widened from
0.60 to 0.65 mm (JLCDFM flags plated slots under 0.61 mm), and the USB-A locating
pegs made non-plated (the import made them plated holes with no ring).

## Files

| Path | What |
| --- | --- |
| `circuit.py` | the circuit as code (SKiDL), with JLCPCB part numbers |
| `checks.py` | design-intent checks on the netlist |
| `sim/` | ngspice power-path model and scenarios |
| `layout.py`, `route.py` | placement and locked power path, Freerouting, pours, silkscreen (KiCad Python) |
| `rules/` | JLCPCB 2-layer rules and net classes (`.kicad_pro`, `.kicad_dru`) |
| `fab.py` | gerbers, separate PTH/NPTH drills, BOM, CPL |
| `gerber_check.py`, `gerber_crosscheck.py`, `gerber_faults.py` | independent check of the fab files (pygerber, then gerbonara), and fault injection through both |
| `flash_diagram.py` | draws `out/j4-flashing.png`, the J4 wiring for the first flash, from the board file |
| `lib/` | LCSC symbols and footprints, JLCPCB tooling hole |
| `out/zbusb.kicad_pcb` | the board (open in KiCad) |
| `out/fab/` | files to upload to JLCPCB |
