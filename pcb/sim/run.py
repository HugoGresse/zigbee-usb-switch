# SPDX-License-Identifier: MIT
"""Power-path scenarios for the rev A board, simulated with ngspice.

Each scenario drives the input (a USB charger behind a cable), the load switch
enable and the output load, and asserts the outcome from `.meas` results.
`info` scenarios print their values without pass/fail: they document a known
limit rather than a requirement. Exit code 1 when any assertion fails.
"""

import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

LIB = Path(__file__).parent / "board_power.lib"

ABS_MAX_VIN = 6.0  # AP22811 IN absolute maximum (XC6206: 7.0 V)


@dataclass
class Scenario:
    name: str
    sources: str
    stop: float
    measures: dict[str, str]
    expect: dict[str, tuple[float, float]] = field(default_factory=dict)
    params: str = ""
    step: str = "2u"
    info: bool = False


def pwl(*points):
    return "PWL(" + " ".join(f"{t} {v}" for t, v in points) + ")"


def charger(volts=5.1, at=1e-3, cable_l="1u", cable_r=0.05, r_src=0.03):
    """A charger already at `volts`, its cable plugged in at `at` seconds (contact closes in 100 ns;
    1 nF of connector and pad capacitance).
    1 m of USB-C cable: ~1 uH loop inductance; 50 mohm round trip is a short, thick (worst-ringing) cable."""
    return (f"V_src src 0 {volts}\nR_src src src_r {r_src}\n"
            f"S_plug src_r cab plug 0 SPLUG\nV_plug plug 0 {pwl((0, 0), (at, 0), (at + 100e-9, 1))}\n"
            ".model SPLUG SW(Ron=1m Roff=1e9 Vt=0.5 Vh=0.1)\n"
            f"L_cab cab cab_r {cable_l}\nR_cab cab_r vbus_in {cable_r}\nR_leak vbus_in 0 1Meg\nC_conn vbus_in 0 1n\n")


def enable(*points):
    return f"V_en en 0 {pwl(*points)}\n"


ON, OFF = enable((0, 1)), enable((0, 0))
NO_LOAD = "R_load vout 0 1Meg\n"


def deck(scenario):
    meas = "\n".join(f".meas tran {key} {expr}" for key, expr in scenario.measures.items())
    return f"""* {scenario.name}
.include {LIB}
X1 vbus_in vout v3v3 en BOARD {scenario.params}
{scenario.sources}
.options reltol=1e-4 method=gear rshunt=1e10 itl4=100
.tran {scenario.step} {scenario.stop} 0 {scenario.step} uic
{meas}
.end
"""


def run(scenario):
    with tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False) as handle:
        handle.write(deck(scenario))
    output = subprocess.run(["ngspice", "-b", handle.name], capture_output=True, text=True).stdout
    values = {}
    for key in scenario.measures:
        match = re.search(rf"^{key.lower()}\s*=\s*([-+0-9.eE]+)", output, re.MULTILINE)
        values[key] = float(match.group(1)) if match else None
    return values, output


HOT_PLUG = {"vin_max": "MAX v(X1.vin) FROM=1m TO=3m", "v3v3_final": "FIND v(v3v3) AT=9m"}
SCENARIOS = [
    Scenario(
        "hot-plug, 1 m thick cable (1 uH, 50 mohm), output off: VIN stays under the switch's 6 V absolute maximum",
        charger() + OFF + NO_LOAD, 10e-3, HOT_PLUG,
        {"vin_max": (5.0, ABS_MAX_VIN - 0.1), "v3v3_final": (3.2, 3.35)},
    ),
    Scenario(
        "same hot-plug with a plain 10 uF ceramic on VIN instead (why the damper is there)",
        charger() + OFF + NO_LOAD, 10e-3, HOT_PLUG,
        {"vin_max": (ABS_MAX_VIN, 20)}, params="damp=0 cin=5.7u",
    ),
    Scenario(
        "hot-plug, 5.5 V charger (USB-C vSafe5V maximum), thick 1 m cable: VIN under 6 V",
        charger(volts=5.5) + OFF + NO_LOAD, 10e-3, HOT_PLUG,
        {"vin_max": (5.0, ABS_MAX_VIN - 0.1)},
    ),
    Scenario(
        "hot-plug, 2 m cable (2 uH, 100 mohm), 5.25 V charger: VIN under 6 V",
        charger(volts=5.25, cable_l="2u", cable_r=0.1) + OFF + NO_LOAD, 10e-3, HOT_PLUG,
        {"vin_max": (5.0, ABS_MAX_VIN - 0.1)},
    ),
    Scenario(
        "hot-plug with the output already enabled into a 2 A device (restore-state power-up)",
        charger() + ON + "R_load vout 0 2.4\n", 15e-3,
        {"vin_max": "MAX v(X1.vin) FROM=1m TO=15m", "v3v3_min": "MIN v(v3v3) FROM=5m TO=15m",
         "vout_final": "FIND v(vout) AT=14m"},
        {"vin_max": (4.5, ABS_MAX_VIN - 0.1), "v3v3_min": (3.0, 3.35), "vout_final": (4.5, 5.1)},
    ),
    Scenario(
        "output on, 2 A load, 5.0 V charger, 1 m cable (100 mohm): output voltage and losses",
        charger(volts=5.0, cable_r=0.1) + enable((0, 0), (5e-3, 0), (5.01e-3, 1)) + "R_load vout 0 2.3\n", 20e-3,
        {"vout": "FIND v(vout) AT=19m", "load_a": "FIND par('v(vout)/2.3') AT=19m",
         "switch_mw": "FIND par('(v(X1.vin)-v(vout))*v(vout)/2.3*1000') AT=19m",
         "fuse_mw": "FIND par('(v(vbus_in)-v(X1.vin))*v(vout)/2.3*1000') AT=19m"},
        # USB 2.0 allows 4.75 V at a host port, 4.4 V at the device after a hub; the cable eats 0.2 V before the board.
        {"vout": (4.5, 5.0), "load_a": (1.95, 2.2), "switch_mw": (0, 350), "fuse_mw": (0, 100)},
    ),
    Scenario(
        "switching on into a 2 A device with 10 uF input capacitance: module supply never dips",
        charger(cable_r=0.1) + enable((0, 0), (5e-3, 0), (5.01e-3, 1)) + "R_load vout 0 2.4\nC_dev vout 0 10u\n", 15e-3,
        {"vin_min": "MIN v(X1.vin) FROM=5m TO=15m", "v3v3_min": "MIN v(v3v3) FROM=5m TO=15m",
         "inrush_max": "MAX i(V_src) FROM=5m TO=15m"},
        {"vin_min": (4.4, 5.2), "v3v3_min": (3.25, 3.35), "inrush_max": (-3.3, 0)},
    ),
    Scenario(
        "hard short on the output while delivering 2 A: limit folds back, no VIN spike, module keeps running",
        charger() + ON + "R_load vout 0 2.4\nS_short vout 0 short 0 SSHORT\n"
        f"V_short short 0 {pwl((0, 0), (8e-3, 0), (8.0001e-3, 1))}\n.model SSHORT SW(Ron=10m Roff=1e9 Vt=0.5 Vh=0.1)\n",
        16e-3,
        {"vin_max": "MAX v(X1.vin) FROM=8m TO=16m", "v3v3_min": "MIN v(v3v3) FROM=8m TO=16m",
         "short_current": "FIND par('-i(V_src)') AT=15m"},
        {"vin_max": (4.5, ABS_MAX_VIN - 0.1), "v3v3_min": (3.25, 3.35), "short_current": (0, 0.5)},
    ),
    Scenario(
        "overload (wants ~4 A) at the worst-case 3.2 A limit: current held, fuse below its 3 A x 2 opening zone",
        charger() + ON + "R_load vout 0 2.4\nS_over vout 0 over 0 SOVER\n"
        f"V_over over 0 {pwl((0, 0), (8e-3, 0), (8.01e-3, 1))}\n.model SOVER SW(Ron=2.4 Roff=1e9 Vt=0.5 Vh=0.1)\n", 15e-3,
        {"input_current": "FIND par('-i(V_src)') AT=14m", "vin_min": "MIN v(X1.vin) FROM=5m TO=15m"},
        {"input_current": (2.0, 3.3), "vin_min": (4.3, 5.2)}, params="ilim=3.2",
    ),
    Scenario(
        "switching a 2 A load off: cable inductance kick stays under 6 V",
        charger() + enable((0, 1), (8e-3, 1), (8.01e-3, 0)) + "R_load vout 0 2.4\n", 16e-3,
        {"vin_max": "MAX v(X1.vin) FROM=8m TO=16m", "vout_end": "FIND v(vout) AT=15.9m"},
        {"vin_max": (4.5, ABS_MAX_VIN - 0.1), "vout_end": (-0.1, 0.5)},
    ),
    Scenario(
        "input unplugged, 5.25 V forced on the output (charger on the output port): nothing flows back into VIN",
        "R_unplugged vbus_in 0 1Meg\n" + OFF
        + "V_back back 0 5.25\nR_back back vout 0.1\n", 10e-3,
        {"vin_max": "MAX v(X1.vin) FROM=1m TO=10m", "back_current_ua": "FIND par('-i(V_back)*1e6') AT=9m"},
        {"vin_max": (-0.1, 0.5), "back_current_ua": (-1, 5)},
    ),
    Scenario(
        "input at 5.0 V, output on, 5.25 V forced on the output: reverse current capped (400 mA comparator)",
        charger(volts=5.0) + ON + "V_back back 0 PWL(0 0 4m 0 4.01m 5.25)\nR_back back vout 0.1\n", 10e-3,
        {"vin_max": "MAX v(X1.vin) FROM=4m TO=10m", "reverse_ma": "MAX par('(v(back)-v(vout))/0.1*1000') FROM=4.5m TO=10m"},
        # the comparator turns the switch off after 2-13 ms (not modelled: the cap holds for the whole run)
        {"vin_max": (4.5, ABS_MAX_VIN - 0.1), "reverse_ma": (0, 450)},
    ),
    Scenario(
        "idle, output off: input current (router listening)",
        charger(volts=5.0) + OFF + NO_LOAD, 20e-3,
        {"idle_ma": "AVG par('-i(V_src)*1000') FROM=15m TO=20m", "idle_mw": "AVG par('-i(V_src)*5000') FROM=15m TO=20m"},
        {"idle_ma": (8.0, 10.0), "idle_mw": (40, 50)},
    ),
    Scenario(
        "broken 9 V charger (1 ohm output resistance): TVS clamps, fuse does NOT blow - not protected",
        charger(volts=9.0, r_src=1.0) + OFF + NO_LOAD, 20e-3,
        {"vin_steady": "FIND v(X1.vin) AT=19m", "tvs_current": "FIND par('-i(V_src)') AT=19m"},
        info=True,
    ),
]


def main():
    failures = 0
    for scenario in SCENARIOS:
        values, output = run(scenario)
        print(f"\n== {scenario.name}{' (info)' if scenario.info else ''}")
        if scenario.info:
            for key, value in values.items():
                print(f"  INFO  {key} = {value}")
        for key, (low, high) in scenario.expect.items():
            value = values.get(key)
            ok = value is not None and low <= value <= high
            failures += not ok and not scenario.info
            print(f"  {'PASS' if ok else 'FAIL'}  {key} = {value} (expected {low} .. {high})")
        if any(value is None for value in values.values()):
            print("\n".join(line for line in output.splitlines() if "rror" in line)[:2000])
    print(f"\n{failures} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
