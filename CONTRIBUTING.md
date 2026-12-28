# Contributing

Reports from real boards are the most useful contribution: range, temperature at 2 A,
Zigbee2MQTT, the printed enclosure. Open an issue with what you measured and how.

## Set up

Install KiCad 10, ngspice and Python 3.12 or later, then run `make setup`. `make` lists every
command. KiCad is found in `/Applications`, `~/Applications` or on the `PATH`; set `KICAD_APP`,
`KICAD_CLI`, `KICAD_SHARE` or `KICAD_PYTHON` if yours is elsewhere.

## Before a pull request

```bash
make lint test verify
```

## Change the board

`pcb/out/zbusb.kicad_pcb` is the rev A that was built. Freerouting does not give the same result
twice, so `make rebuild` makes a **different board** and overwrites `pcb/out/`. Rebuild only for a
new revision, and rename the revision in `fab.py` and in the silkscreen text of `route.py`.

1. Edit `circuit.py`. Add the matching check to `checks.py`, and a scenario to `sim/run.py` if
   the power path changes.
2. Adjust the placement in `layout.py`.
3. Install Java 25 or later and [Freerouting 2.5.0](https://github.com/freerouting/freerouting/releases/tag/v2.5.0),
   the version used for rev A, then:

   ```bash
   FREEROUTING_JAR=~/Downloads/freerouting-2.5.0.jar make rebuild
   ```

4. Read [Known limits](docs/verification.md#known-limits): a new revision is the time to fix them.

## Licence

By contributing you agree that hardware and documentation are published under CERN-OHL-S-2.0 and
scripts under MIT.
