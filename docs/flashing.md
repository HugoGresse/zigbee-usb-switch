# Flashing the board

The ZTU module is flashed once over a single data line, SWS, through the six holes of J4.
Two routes were used on the rev A boards:

| Route | Needs | Checks the result | Time |
| --- | --- | --- | --- |
| [USB-UART adapter](#with-a-usb-uart-adapter) (start here) | a 3.3 V CH340G or FT232RL adapter | no: watch the LED | 90 s |
| [M5StickS3](#with-an-m5sticks3) | an M5StickS3 and PlatformIO | yes: reads everything back | about 3 min, plus the read-back |

## Rules that protect the module

- **Never put 5 V on J4.** The module's pins accept 3.6 V at most.
- **Leave J4 pin 2 (3V3) unconnected.** The board makes its own 3.3 V from its USB-C input; a
  second supply would fight it.
- **Power the board first, then connect SWS.** When you finish, disconnect SWS before the power.

## J4

![Where J4 is and how to wire it](../pcb/out/j4-flashing.png)

| Pin | Signal | Connect |
| --- | --- | --- |
| 1 (square pad) | GND | yes |
| 2 | +3V3 | **no** |
| 3 | SWS | yes |
| 4 | RST, 10 kΩ pull-up | yes, if the adapter has RTS |
| 5, 6 | UART_TX, UART_RX | no, not used by this firmware |

Solder a 2×3 header with a 2.54 mm pitch, or hold pins in the holes.

## With a USB-UART adapter

1. Set the adapter's voltage jumper to **3.3 V**. Plug it in and measure TXD to GND with a
   multimeter: about 3.3 V. If it reads 5 V, stop.
2. Install the tools and download the firmware (its SHA-256 is checked):

   ```bash
   make setup firmware
   ```

3. Power the board from its USB-C input, then wire GND to pin 1, TXD to pin 3, and RTS to pin 4.
4. Find the port with `ls /dev/cu.*` on macOS or `ls /dev/ttyUSB*` on Linux, and flash:

   ```bash
   make flash PORT=/dev/cu.wchusbserial110
   ```

5. Wait for `written 182125 B`. Disconnect the adapter, then unplug the board and plug it back in.
6. The NET LED blinks half a second on, half a second off: done. [Pair it](build.md#3-pair-it).

Without an RTS pin, leave pin 4 open. The script also sends a reset over SWS, which works when
the firmware already in the module leaves SWS enabled. If it fails, touch pin 4 to pin 1 for half
a second while the script prints `activate`.

[`uartswire.py`](../firmware/uartswire.py) does what pvvx's
[web flasher](https://pvvx.github.io/ATC_MiThermometer/USBCOMFlashTx.html) does, but waits for each
transfer to finish before the erase and write delays, which a browser cannot guarantee.

## With an M5StickS3

This turns an M5StickS3 into a real SWS programmer that reads the flash back and compares it.
Build and load its firmware first: [sticks3-programmer](../firmware/sticks3-programmer/README.md).

| M5StickS3, HAT2 header | Through | Board |
| --- | --- | --- |
| GND | wire | J4 pin 1 |
| G5 | 330 Ω | J4 pin 3 (SWS) |
| G6 | 330 Ω | J4 pin 4 (RST) |

Keep **G0 free**: anything touching it makes the StickS3 start in download mode. Do not connect
its 5 V, battery or 3.3 V pins to the board.

1. Plug in the StickS3 and press its power button once. The screen stays black.
2. Power the board from USB-C, then wire it as above.
3. Check the link:

   ```bash
   .venv/bin/python firmware/swscmd.py SWSTEST STAT
   ```

   Expect `+OK SWS dziala w obie strony` ("SWS works both ways") and status registers at `0x00`.
4. Flash, read back and compare:

   ```bash
   .venv/bin/python firmware/swsflash.py firmware/images/tlc_switch-1.1.3-ec57f81b.bin
   ```

   It must end with `differing bytes: 0`. Add `--verify-only` to check a board without writing.
5. Disconnect pins 3 and 4, then GND, and power-cycle the board.

## Troubleshooting

**USB-UART adapter**

| Symptom | Check |
| --- | --- |
| NET LED stays dark after a power cycle | the image did not land: check that GND is connected and TXD is at 3.3 V, then flash again |
| Still dark | connect RTS, or reset by hand; try 115200 baud by adding `BAUD=115200` |
| Still dark | use a programmer that reads back, to see what fails |

**M5StickS3**

| Symptom | Check |
| --- | --- |
| No USB port | StickS3 off (press the button once), or a charge-only cable |
| Console silent, boot log says `DOWNLOAD` | something is touching G0 |
| `SWSTEST` fails | GND wire, G5 to pin 3, board powered |
| `STAT` shows SR1 other than `0x00` | flash protected: run `swscmd.py UNLOCK STAT`, then flash again |
| Read-back differs | run `swscmd.py "RDHEX 0x100 256"` on an erased area: any byte other than `FF` is a read error |

## What did not work

An **Arduino Nano as a USB-UART bridge**, with a resistor divider from 5 V. It erased the flash but
did not reliably leave a bootable image, and the web flasher cannot read back to say why. Use a
real 3.3 V adapter.

## Updating later

Once a board is on the network, the firmware updates over the air from Zigbee2MQTT or ZHA: see
the upstream [updating guide](https://github.com/romasku/tuya-zigbee-switch/blob/main/docs/updating.md).
Over-the-air updates have not been tried on this board.
