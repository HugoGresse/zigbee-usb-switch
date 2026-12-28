# Design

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
    hdr["J4 header"] ---|"SWS, RST"| ztu
```

| Front | Back |
| --- | --- |
| ![Front](../pcb/out/render-top.png) | ![Back](../pcb/out/render-back.png) |

## Choices worth knowing

- **Off until told otherwise.** A 100 kΩ pull-down keeps the load switch off until the firmware
  drives it.
- **An output that is off looks unplugged.** The USB-C output's Rp resistors hang from the switched
  rail, so a device sees no charger, not a charger without power.
- **Hot-plug damper.** With a plain 10 µF ceramic on the input, plugging in a cable makes the rail
  ring to 7.6 V in simulation, past the load switch's 6 V limit. The bulk capacitors therefore sit
  behind 0.5 Ω, close to the cable's impedance, which brings the peak down to 5.6 V.
- **USB-A charging port.** D+ and D− are shorted together (BC1.2), so most devices draw more than
  500 mA.
- **No USB-PD.** The input asks for plain 5 V. A compliant charger never sends more.
- **Antenna.** The module's antenna hangs over a 21.8 × 5.3 mm notch in the board edge, with no
  board or copper under it.
- **Power path routed by script.** The 2 A tracks are 0.8 mm wide, placed by `layout.py` and locked.
  Only signals are autorouted.
- **Two connections left open.** The switch's fault output is not wired: the firmware has no use for
  it. The ZTU's bottom pad is soldered but on no net: its datasheet does not name it.

## Pin map

The board copies the pinout of the firmware's existing *ZTU dev board 2* build
(`BOARD__ZIGBEE_ZTU_2`), so its prebuilt router image runs unmodified. Its configuration string is
`TUYA;DEV-ZTU2;LD7;SA0u;RC1;IB6;M;`, and `checks.py` checks every entry against the netlist.

| ZTU pad | GPIO | Net | Configuration entry |
| --- | --- | --- | --- |
| 2 | D7 | LED NET, 1 kΩ, active high | `LD7`, network LED |
| 6 | A0 | button to GND, 10 kΩ pull-up | `SA0u`, switch input |
| 19 | C1 | load switch enable, 100 kΩ pull-down | `RC1`, "relay" |
| 5 | B6 | LED ON, 1 kΩ, active high | `IB6`, follows the output |
| 4 | SWS | J4 pin 3 | flashing |
| 18 | RST | J4 pin 4, 10 kΩ pull-up | flashing |
| 15, 16 | B1, B7 | J4 pins 5, 6 | not used |

To change the behaviour, edit that string from Zigbee2MQTT or add an entry to the firmware's
`device_db.yaml`. There is no need to fork the firmware.

## Parts

33 assembled parts, 19 lines, listed in
[`zbusb-rev-a-bom.csv`](../pcb/out/fab/zbusb-rev-a-bom.csv) with their LCSC numbers. The main ones:

| Part | Function | LCSC |
| --- | --- | --- |
| Tuya ZTU | Zigbee module | C2897599 |
| AP22811AW5-7 | load switch | C3001660 |
| XC6206P332MR | 3.3 V regulator | C5446 |
| SMF5.0A | input and output TVS | C193402 |
| 0466003.NRHF | 3 A fast fuse | C14165 |
| TYPE-C 6P | USB-C connectors | C456012 |
| BX-TYPE-A-MWT4P | USB-A connector | C18077687 |
