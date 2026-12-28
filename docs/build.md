# Build guide

From nothing to a paired switch. Allow one to two weeks for the boards, then under an hour.

## 1. Order the board

At [JLCPCB](https://jlcpcb.com), with the files in [`pcb/out/fab/`](../pcb/out/fab):

1. Upload `zbusb-rev-a-gerbers.zip`. Settings: **2 layers**, 1.6 mm, any colour, lead-free HASL.
2. Enable **PCB Assembly**: Economic, top side, **Tooling holes: Added by Customer**,
   **Confirm Parts Placement: Yes**.
3. Upload `zbusb-rev-a-bom.csv`, then `zbusb-rev-a-cpl.csv`. All 19 lines should be matched.
   The ZTU module (C2897599) is the part most likely to be out of stock.
4. Check the placement preview before paying:
   - D1, D2: cathode on pad 1, the VIN or VOUT side;
   - both LEDs: anode on pad 1;
   - ZTU: pin 1 top left, antenna over the notch;
   - USB-C connectors: mouths flush with the left and right edges.

J4, the flashing header, is not assembled: the board arrives with six bare holes.

## 2. Flash it

The module arrives with an unknown Tuya image, so a new board does nothing useful until it is
flashed. This is done once, over three wires. Later updates go over the air.

You need a USB-UART adapter that can be **set to 3.3 V** (CH340G, CH340C or FT232RL).
Follow [flashing.md](flashing.md). When it has worked, the NET LED blinks evenly, half a second
on and half a second off: the board is looking for a network.

## 3. Pair it

For the first pairing, keep the board within a metre of the coordinator.

**Home Assistant (ZHA)**, tested:

1. *Settings → Devices & services → Zigbee Home Automation → Add device*.
2. Power the board from USB-C. It looks for a network on its own while the NET LED blinks.
3. It joins and appears as an on/off device.

**Zigbee2MQTT**, not tested on this board: install the firmware's
[external converter](https://github.com/romasku/tuya-zigbee-switch/tree/main/zigbee2mqtt/converters)
first, then enable *Permit join*.

If it does not join, or to move it to another network, press the button many times in a row: that
resets the network settings.

To restore the previous state after a power cut, set *power-on behaviour* to *previous* in the
device settings. ZHA may need the firmware's
[quirk](https://github.com/romasku/tuya-zigbee-switch/tree/main/zha) to show every setting.

## 4. Use it

| | |
| --- | --- |
| Single USB-C, alone on its side | input, from a 5 V charger that can give 2 A or more |
| USB-C and USB-A, on the other side | outputs, switched together, 2 A in total |
| Button, one press | toggles the output, with or without a network |
| Button, many presses | resets the network settings |
| NET LED blinking | not on a network yet |
| ON LED | output on |

The board carries power only, so a computer never detects it.

## 5. Print the enclosure

Two parts, no supports: see [enclosure/README.md](../enclosure/README.md).
