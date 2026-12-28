# Board

Rev A as code: the circuit, placement, power routing, simulation and checks are Python scripts.
For the design itself see [docs/design.md](../docs/design.md), for ordering [docs/build.md](../docs/build.md),
for what the checks prove [docs/verification.md](../docs/verification.md).

| Path | Content |
| --- | --- |
| `circuit.py` | the circuit (SKiDL), with LCSC part numbers |
| `checks.py` | design-intent checks on the netlist |
| `sim/` | ngspice model of the power path and its scenarios |
| `layout.py`, `route.py` | placement and locked power tracks, then Freerouting, ground pours and silkscreen |
| `fab.py` | gerbers, drills, BOM and placement file for JLCPCB |
| `gerber_check.py`, `gerber_crosscheck.py`, `gerber_faults.py` | independent checks of the fabrication files |
| `verify.py` | runs all of the above on a copy and compares with the committed files (`make verify`) |
| `rebuild.sh` | places and routes a new board, overwriting `out/` (`make rebuild`) |
| `flash_diagram.py` | draws the J4 wiring from the board file |
| `rules/` | JLCPCB two-layer design rules and net classes |
| `lib/` | symbols and footprints |
| `out/zbusb.kicad_pcb` | the rev A board: open it in KiCad 10 |
| `out/fab/` | the files sent to JLCPCB |

There is no KiCad schematic: `circuit.py` is the schematic, and the
[block diagram](../docs/design.md#block-diagram) is the overview.

The parts in `lib/` were imported from LCSC/EasyEDA with
[easyeda2kicad](https://github.com/uPesy/easyeda2kicad.py), then two footprints were corrected by
hand: the USB-C shell slots widened from 0.60 to 0.65 mm, JLCPCB's minimum for plated slots, and
the USB-A locating pegs made unplated.
