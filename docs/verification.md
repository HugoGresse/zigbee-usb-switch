# Verification

What is known about rev A, how it is known, and what is not.

## On real boards

Five boards were assembled by JLCPCB (Economic assembly) and flashed in November 2026.

| Checked | Result |
| --- | --- |
| Flashing with a CH340G adapter and with an M5StickS3 | works; one board read back identical to the file |
| 3.3 V rail | 3.36 V |
| Pairing with Home Assistant, ZHA | works |
| Switching the output remotely | works |
| Button and both LEDs | work |

Zigbee2MQTT, over-the-air updates, load at 2 A, temperature, idle draw and radio range have
**not** been tested on hardware.

## By `make verify`

It works on a temporary copy and changes nothing in the repository.

| Step | What it proves |
| --- | --- |
| `circuit.py` | the netlist builds from code with no electrical rule error |
| `checks.py`, 37 checks | USB-C resistors, fuse path, TVS and LED polarity, switch pinning, no 5 V on a module pin, firmware pin map |
| `sim/run.py`, 14 ngspice scenarios | hot-plug, load steps, short circuit, overload, back-feed and idle stay within the parts' limits |
| KiCad DRC | JLCPCB's two-layer rules: no error, no open connection |
| `gerber_check.py` | the copper in the gerbers reproduces the netlist pad for pad; clearances, holes, paste, mask, antenna area |
| `gerber_crosscheck.py` | a second, independent gerber parser reads the same thing |
| `gerber_faults.py` | six faults put in on purpose are all caught, by both parsers |
| comparison | parts, BOM, placement and gerbers equal the committed ones, dates aside |

The simulation uses behavioural models written for this board, not the manufacturers' models.

| Simulated | Value |
| --- | --- |
| Input peak when plugging in | 5.16 to 5.56 V, limit 6 V |
| Output at 2 A, 5.0 V charger, 100 mΩ cable | 4.54 V, of which the board drops about 0.17 V |
| Load switch loss at 2 A | 0.32 W |
| Hard short on the output | folds back to 0.31 A, the module keeps running |
| Idle, output off | 8.9 mA, 45 mW |

## Known limits

1. **Temperature at 2 A is not measured.** The load switch is estimated to rise by 50 to 60 °C in
   free air, below its 140 °C shutdown. The enclosure will add to that.
2. **The USB-A connector is rated 1.5 A.** Drawing 2 A from it alone is outside its rating.
3. **A faulty charger can destroy the board.** One that sends 9 V without being asked holds the
   input near 7.3 V in simulation, above the load switch's 6 V limit, without blowing the fuse.
4. **The voltage drops under load**, mostly in the charger and the cable. Devices that need a firm
   5 V may complain near 2 A.
5. **The antenna is close to metal.** The USB shells sit 9 to 13 mm away and a J4 header about 4 mm,
   against the 15 mm the module's datasheet recommends. Range is not measured.
6. **The ZTU's bottom pad is not grounded**, because its datasheet does not name it.
7. **Not a certified product.** No CE, FCC or safety test has been done.
