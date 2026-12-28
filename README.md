# Zigbee USB switch

[![quality](https://github.com/HugoGresse/zigbee-usb-switch/actions/workflows/quality.yaml/badge.svg)](https://github.com/HugoGresse/zigbee-usb-switch/actions/workflows/quality.yaml)
[![Hardware licence: CERN-OHL-S-2.0](https://img.shields.io/badge/hardware-CERN--OHL--S--2.0-blue)](LICENSE)
[![Scripts licence: MIT](https://img.shields.io/badge/scripts-MIT-blue)](LICENSES/MIT.txt)

A small inline board that switches any 5 V USB device on and off over Zigbee, from
Home Assistant or Zigbee2MQTT. Charger in on one side, lamp, fan or speaker on the other.

<p align="center">
  <img src="pcb/out/render-iso.png" width="620" alt="3D render of the rev A board">
  <br><em>KiCad render of rev A. The Zigbee module, connectors, button and LEDs have no 3D model and show as bare pads.</em>
</p>

- **Solid state**: a current-limited load switch, no relay, no click.
- **USB-C in, USB-C and USB-A out**, both outputs switched together. 5 V, 2 A in total.
- **Zigbee router**: always listening, and extends your mesh.
- **Local control**: a button toggles the output; one LED shows the network, one the output.
- **Open firmware**: runs [tuya-zigbee-switch](https://github.com/romasku/tuya-zigbee-switch)
  unmodified, on a Tuya ZTU module (Telink TLSR8258).
- **Reproducible**: the circuit is code, and one command rebuilds the fabrication files and
  proves they match the ones the boards were made from.

## Status

Rev A is a working prototype: five boards were assembled by JLCPCB and flashed in November 2026.

| | |
| --- | --- |
| Joins Home Assistant through ZHA | works |
| Output switched remotely | works |
| Button and LEDs | work |
| Zigbee2MQTT | expected to work, **not tested** |
| Full load at 2 A, temperature, radio range | simulated or estimated, **not measured** |
| 3D-printed enclosure | designed, **not test-printed** |
| CE / FCC | **not tested or certified** |

> [!WARNING]
> This is a prototype for people who build their own electronics. Do not leave it unattended
> with a load near 2 A until you have checked its temperature yourself. Read the
> [known limits](docs/verification.md#known-limits) first.

## Build one

1. **Order** the assembled board with the three files in [`pcb/out/fab/`](pcb/out/fab).
2. **Flash** it once, with a 3.3 V USB-UART adapter that costs a few euros.
3. **Pair** it with Home Assistant or Zigbee2MQTT.
4. **Print** the [enclosure](enclosure/README.md).

[docs/build.md](docs/build.md) walks through every step. JLCPCB quoted about $72 for five
assembled boards in November 2026, before shipping and taxes.

## Specifications

| | |
| --- | --- |
| Input | USB-C, 5 V, power only |
| Outputs | USB-C and USB-A, 5 V, **2 A in total**, power only (no data, no USB-PD) |
| Switch | AP22811A: 50 mΩ, 2.2 to 3.2 A current limit, reverse-current blocking |
| Protection | 3 A fuse, TVS diodes on input and output, hot-plug damper |
| Idle draw | about 45 mW (simulated) |
| After a power cut | off, on, or last state (set in the firmware) |
| Board | 46 × 30.5 mm, 2 layers, all assembled parts on the front |
| Enclosure | 50.1 × 34.6 × 15.3 mm, two parts, snap fit |

## Documentation

| | |
| --- | --- |
| [Build guide](docs/build.md) | order, flash, pair, enclose |
| [Flashing](docs/flashing.md) | wiring, commands, troubleshooting |
| [Design](docs/design.md) | block diagram, design choices, pin map |
| [Verification](docs/verification.md) | what is checked and how, known limits |
| [Enclosure](enclosure/README.md) | print settings, dimensions, assembly |
| [Contributing](CONTRIBUTING.md) | how to change the board and test it |

## Reproduce the fabrication files

You need [KiCad 10](https://www.kicad.org/download/), [ngspice](https://ngspice.sourceforge.io/)
and Python 3.12 or later, on macOS or Linux.

```bash
make setup
```

```bash
make verify
```

`make verify` rebuilds the netlist, BOM, placement file and gerbers in a temporary folder, runs
the electrical, simulation, layout and gerber checks, then compares the result with the committed
files. Only the date lines may differ. CI runs the same command on every change.

## Repository

| Path | Content |
| --- | --- |
| [`pcb/`](pcb/README.md) | circuit, layout, simulation and checks, all as Python |
| [`pcb/out/`](pcb/out) | the rev A board and its fabrication files, exactly as ordered |
| [`firmware/`](firmware/README.md) | flashing tools and the pinned firmware download |
| [`enclosure/`](enclosure/README.md) | STL, STEP and source of the case |
| [`docs/`](docs) | guides |

## Licence

- Hardware (`pcb/` design files, `enclosure/`) and documentation:
  [CERN-OHL-S-2.0](LICENSE). You may make, change and sell it; publish your changes under the
  same licence.
- Scripts (`*.py`, `*.sh`, `Makefile`, workflows): [MIT](LICENSES/MIT.txt).
- [`firmware/sticks3-programmer/`](firmware/sticks3-programmer) is a patch to someone else's
  project, under its [PolyForm Noncommercial licence](firmware/sticks3-programmer/LICENSE).

Copyright 2026 Hugo Gresse. Source: <https://github.com/HugoGresse/zigbee-usb-switch>

Zigbee is a trademark of the Connectivity Standards Alliance. This project is not affiliated
with the Alliance, Tuya, or any other company named here.

## Credits

- [romasku/tuya-zigbee-switch](https://github.com/romasku/tuya-zigbee-switch), the firmware.
- [pvvx](https://github.com/pvvx/ATC_MiThermometer), whose web flasher `uartswire.py` is a port of.
- [kruzio1985/SwsProgrammer](https://github.com/kruzio1985/SwsProgrammer-N16R8), the base of the
  M5StickS3 programmer.
