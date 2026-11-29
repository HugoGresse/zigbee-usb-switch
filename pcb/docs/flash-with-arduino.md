# Flashing the ZTU module

How to flash the Tuya ZTU (Telink TLSR8258) on this board: with an M5StickS3 SWS
programmer, a 3.3 V USB-UART adapter, and what failed with an Arduino.

**What worked (2026-11-27, first board): an M5StickS3 running a port of the
SwsProgrammer firmware**, a real SWS master that writes and reads back. The image
read back identical to the file (SHA-256 match) and the NET LED blinked after a
power cycle.

**Also worked (2026-11-29): a 3.3 V CH340G USB-UART adapter**, TX → SWS, driven by
[`../tools/uart-swire/uartswire.py`](../tools/uart-swire/uartswire.py) (Python port
of pvvx's web flasher). 182 KB in 90 s, NET LED blinked after a power cycle. TX only:
no read-back, check with the StickS3 `--verify-only` if in doubt.

**What did not:** an Arduino Nano (CH340) used as a TX-only bridge for pvvx's web
flasher. It erased the flash but never left a bootable image, and the web flasher
cannot read back, so it never said why. The section is kept below for reference.
No Arduino (AVR) sketch that speaks Telink SWS exists.

## Contents

- [Route that works: M5StickS3 SWS programmer](#route-that-works-m5sticks3-sws-programmer)
- [Other native SWS programmers](#other-native-sws-programmers)
- [Arduino as a USB-UART bridge (tried, not recommended)](#arduino-as-a-usb-uart-bridge-tried-not-recommended)
- [Nano bridge step-by-step (tried, failed)](#nano-bridge-step-by-step-tried-failed)
- [How the web flasher works](#how-the-web-flasher-works)
- [3.3 V USB-UART adapter (CH340G, worked)](#33-v-usb-uart-adapter-ch340g-worked)
- [Sources](#sources)

## Hard rules

- **Never 5 V on any J4 pin.** ZTU IOs are 3.6 V max. Every Arduino (Uno, Nano, Mega,
  Leonardo) has 5 V logic; ESP32 boards are 3.3 V.
- **J4.2 (+3V3) stays unconnected** to the programmer. The board is powered from its
  own USB-C input; the programmer's 5 V, 3V3 or battery pins never go to J4.
- **Power the board before connecting SWS**, and unplug SWS before removing board
  power: an idle UART line is high, and a high line into an unpowered module feeds it
  through its protection diodes.

J4 reminder (pin 1 = square pad, nearest the top edge, see `../out/j4-flashing.png`):

| J4 | Signal | Used here |
| --- | --- | --- |
| 1 | GND | yes |
| 2 | +3V3 | **no, leave open** |
| 3 | SWS | yes |
| 4 | RST (10 k pull-up to 3V3) | yes (StickS3) / manual reset (Nano) |
| 5 | UART_TX (module B1) | no |
| 6 | UART_RX (module B7) | no |

## Route that works: M5StickS3 SWS programmer

The M5StickS3 (ESP32-S3-PICO-1-N8R8) runs a port of
[kruzio1985/SwsProgrammer](https://github.com/kruzio1985/SwsProgrammer-N16R8): it
bit-bangs Telink SWS on one GPIO (open drain), drives RST, erases and writes the
module's flash through its MSPI registers and reads every block back. The port, the
host scripts and the build steps are in [`../tools/sticks3-sws/`](../tools/sticks3-sws/).
A complete buildable copy with history (branch `m5sticks3`) is on Hugo's machine in
`~/projects/perso/SwsProgrammer-StickS3`, with a ready image
`firmware/sws_programmer_m5sticks3_g5g6.bin` (write at address 0).

Three fixes to the upstream code were needed before it could flash this module:

| Symptom | Cause | Fix in the patch |
| --- | --- | --- |
| web upload: `-ERR brak pliku (pole: firmware)` | upload handler registered after the routes (`WebServer::on` copies it at registration) | register it first |
| about 1 % of bytes read with bit 0 = 0 (`FE` instead of `FF`), every write fails its read-back | busy-wait bit timing with interrupts enabled | interrupts masked per SWS byte |
| `-ERR timeout przy odbiorze danych` during `WRITE` | USB CDC RX buffer 256 B, blocks are 512 B | 4 KB buffer |

A 2 kΩ pull-up from J4.3 to J4.2 was tried for the read errors and changed nothing;
it is not needed.

### Wiring

HAT2 header on the StickS3 (2×8, pin names printed on the case):

| StickS3 HAT2 | Board J4 |
| --- | --- |
| **GND** (inner row, end) | J4.1 GND |
| **G5** (outer row, across from GND) → 330 Ω → | J4.3 SWS |
| **G6** (outer row, across from G0) → 330 Ω → | J4.4 RST |

- **G0 must stay free.** A wire or resistor lead touching G0 holds it low and the
  StickS3 boots into download mode (`boot:0x3 (DOWNLOAD(USB/UART0))`) instead of
  running the programmer.
- Never connect 5VIN, EXT 5V, BAT or 3V3_L2 to J4. Avoid G3, G45, G46 (strapping) and
  G43, G44 (UART0).
- The board is powered from its own USB-C, the StickS3 from the Mac.

### Flashing a board

1. Plug the StickS3 into the Mac (USB-C data cable) and press its power button
   **once** (a double press switches it off; the screen stays black with this
   firmware). It shows up as `/dev/cu.usbmodem*`.
2. Power the board from its USB-C, then wire GND, G5 and G6 as above.
3. Check the link (needs `pyserial`):

   ```bash
   python3 -I pcb/tools/sticks3-sws/swscmd.py SWSTEST STAT
   ```

   Expect `+OK SWS dziala w obie strony` ("SWS works both ways") and the flash status
   registers at `0x00`.
4. Flash, read back and reset:

   ```bash
   python3 -I -u pcb/tools/sticks3-sws/swsflash.py pcb/out/firmware/tlc_switch-1.1.3-ec57f81b.bin
   ```

   About 170 s for the write, then the whole image is read back; it must end with
   `differing bytes: 0`, then `target reset`.
5. Disconnect J4.3 and J4.4, then GND, power-cycle the board: the NET LED blinks
   (pairing mode).

The web interface (`SWS-Programmer` Wi-Fi, `http://192.168.4.1`, TLSR825x tab) can do
the same with Flash then Verify, but its CHIP button rebooted the StickS3 when run from
the web page (it works over USB); the USB console route above is the one that was
verified.

### If it fails

| Symptom | Check |
| --- | --- |
| no `/dev/cu.usbmodem*` | StickS3 off (one press of the power button), or a charge-only cable |
| console silent, boot log says `DOWNLOAD` | something on G0 |
| `SWSTEST` fails | GND wire, G5 → J4.3, board powered |
| `STAT` shows SR1 ≠ `0x00` | flash protected: run `swscmd.py UNLOCK STAT`, then flash again |
| read-back differs | run `swscmd.py "RDHEX 0x100 256"` on an erased area: any byte other than `FF` means read errors |

## How the web flasher works

`pvvx.github.io/ATC_MiThermometer/USBCOMFlashTx.html` ("TLSR825x USB-COM Flash Writer",
"TX-SWS only!") needs nothing but a serial port's **TX** line. From its source:

- every SWire bit is sent as one UART byte (`0x80` or `0xfe`), so the 8N1 frame's
  low/high ratio forms the SWS pulse; one data byte costs 10 UART bytes;
- baud list: 115200, 230400, 460800 (default), 921600, 1500000, 2000000;
- there is no separate *Activate* button: **Write to Flash**, **Erase All Flash** and
  **Soft Reset MCU** each start with an activation phase: pulse **DTR and RTS**
  together for 100 ms, send a soft-reset over SWS, then repeat "CPU stop" over SWS for
  the *ActivationTime* (default 5 s; its tooltip suggests a "manual power reset"
  otherwise). The log shows `Activate (5 sec)...` during that window;
- it is TX-only: **the page cannot read anything back**, so it never reports a
  failure. Success is seen on the board (LED) afterwards;
- Web Serial: Chrome or Edge only (not Safari, not Firefox).

romasku's own guide (`docs/flashing/telink.md`) uses this page with an **FT232RL** at
**1500000** baud: TX → SWS, RTS → Reset, "Erase All Flash" then "Write to Flash", and
says the reset wire "is optional if your UART programmer lacks an RTS pin. It may work
without it".

pvvx warns (TLSRPGM issue #2) that FTDI "filters invalid UART characters" and that only
"Chinese USB-UARTs" work with his SWire emulation. That applies to tools that also
*read* SWS through RX (TLSRPGM, TlsrComProg). For the TX-only web flasher, romasku's
FT232RL result shows FTDI is fine.

Write time, from the encoding: about 100 UART bits per firmware byte, so a 250 KB image
takes about 17 s at 1.5 Mbaud and about 4 min at 115200.

## Arduino as a USB-UART bridge (tried, not recommended)

The idea: keep the ATmega328P in reset so its pins float, and use the board's USB-UART
chip directly. On Uno R3 and Nano, that chip's TX reaches **header pin 0 (marked
RX / RX0)** through a 1 kΩ resistor on the Arduino board. So the data going *to* the
target comes out of the pin labelled **RX**, not TX. Pin 1 (TX) is not used.

Hold the ATmega in reset with a jumper from **RESET to GND** (both on the header).
Removing a DIP ATmega from an Uno works too; the jumper is simpler.

### Verdict per board

| Board | USB-UART chip | 1500000 baud? | RTS on a pin? | Verdict |
| --- | --- | --- | --- | --- |
| Nano clone | CH340G / CH340C | yes, listed in the WCH datasheet (50 bps to 2 Mbps) | no: only DTR, through 100 nF to the ATmega reset; CH340 RTS# pin not routed | **works, best Arduino option** |
| Nano (original) | FT232RL | yes, exact (3 MHz / 2) | no: RTS not routed | **works** (romasku used an FT232RL) |
| Uno R3 / Mega 2560 | ATmega16U2 (Arduino usbserial firmware) | **no**: 16 MHz, double speed: the nearest rates are 2 M (UBRR 0) and 1 M; asking for 1.5 M gives 2 M, 33 % off | no: firmware uses DTR only, to the ATmega reset | **probably works at 2000000** (exact on the 16U2) **or 115200** (2 % off); avoid 460800 / 921600 / 1500000 (8 to 33 % off). Untested |
| Uno R4, Nano Every, Leonardo, Micro | native USB MCU or SAMD11 bridge | no plain pass-through; would need a bridge sketch | no | not worth it |

### Level shifting

All three chips run at 5 V on these boards, so pin 0 idles at about 5 V (through the
on-board 1 kΩ). Add **one resistor from pin 0 to GND** to make a divider with that
1 kΩ:

- 1.5 kΩ to GND: 5.0 V × 1.5 / 2.5 = **3.0 V** (3.15 V at 5.25 V USB). Use this.
- 2.2 kΩ gives 3.44 V, too close to 3.6 V: avoid.

With only 330 Ω, 1 kΩ and 2 kΩ at hand (on-board 1 kΩ assumed):

| Combination | J4.3 voltage | Use? |
| --- | --- | --- |
| 330 Ω in series after pin 0, then 2 kΩ to GND | 5 × 2 / 3.33 = **3.0 V** (3.15 V at 5.25 V) | **best**, drawn in the schematic below |
| 1 kΩ + 330 Ω in series from pin 0 to GND | 2.85 V | fine |
| 2 kΩ alone from pin 0 to GND | 3.33 V (3.5 V at 5.25 V) | no, too close to 3.6 V |
| 1 kΩ alone from pin 0 to GND | 2.5 V | no, too close to the 2.3 V high threshold |

At 2 Mbaud a bit lasts 500 ns; the divider's 600 Ω source and a few tens of pF of
wiring give an edge of tens of ns: fine. **Measure pin 0 with the 1.5 kΩ fitted, USB
plugged and port idle, before touching J4.3: it must read 2.7 to 3.3 V.** Some clones
use a different series resistor; adjust the 1.5 kΩ if the reading is out.

A single series resistor without the resistor to GND is **not** enough: it relies on
the module's protection diodes to clamp 5 V. A logic-level shifter (BSS138 board) also
works but its 10 k pull-ups are slow at 1.5 Mbaud; the divider is better here.

### Reset without RTS

None of these boards gives RTS (or a usable DTR) on a pin: DTR only reaches the ATmega
reset through a 100 nF capacitor, 5 V, and that pin is held at GND here. Reset by hand:
**while the log shows `Activate (… sec)...`, short J4.4 (RST) to J4.1 (GND) for about
half a second, then release**. Set *ActivationTime* to 5 or 8 s to have time. The
chip restarts inside the window, gets caught by the "CPU stop" stream, and flashing
continues. RST has a 10 k pull-up, so shorting it to GND is safe. The ZTU runs as a
mains-powered router (no deep sleep), so the SWS soft reset may even work alone, but
since the page cannot tell, do the manual reset every time.

## Other native SWS programmers

A microcontroller that bit-bangs SWS itself (true master, can read back and verify).

| Project | Board | TLSR8258 | Host tool | Raw `.bin` to flash | Status |
| --- | --- | --- | --- | --- | --- |
| [gyimesibalazs/tlsr-c3-flasher](https://github.com/gyimesibalazs/tlsr-c3-flasher) | ESP32-C3 with native USB (Super Mini, XIAO) | yes, "used on real boards" (TLSR8258 boards) | `tlsr_c3.py` (Python, pyserial), also over Wi-Fi | yes: `wf 0 firmware.bin` (write + verify), `ea`, `rf` backup | MIT, new (Nov 2026), 0 stars, author says expect bugs |
| [IsaacDynamo/pico-usb2swire](https://github.com/IsaacDynamo/pico-usb2swire) | Raspberry Pi Pico (RP2040) | TLSR82xx, not named | pvvx `TlsrPgm.py` ("directly compatible") | via TlsrPgm `we` / `ea` | 3 commits, 1 star |
| [pvvx/TLSRPGM](https://github.com/pvvx/TLSRPGM) | Ai-Thinker TB-03F / TB-04 (TLSR8253) + USB-UART, or TLSR8269 USB modules | yes, tested | `TlsrPgm.py` | `we`, `wf`, `ea`, `rf` | reference project by pvvx, 93 stars; needs a Telink module as programmer |
| [MostEmpire/telink-opensource-debugger](https://github.com/MostEmpire/telink-opensource-debugger) | STM32F103 Blue Pill | listed, tested on TLSR8253 only | Windows `.exe` only | `--flash`, `--erase` | GPL-2.0, 3 stars |
| [kruzio1985/SwsProgrammer-N16R8](https://github.com/kruzio1985/SwsProgrammer-N16R8) | ESP32-S3-DevKitC-1 N16R8 | TLSR825x | built-in web UI over its Wi-Fi AP | upload + flash | non-commercial licence, 1 star |
| same, ported ([`../tools/sticks3-sws/`](../tools/sticks3-sws/)) | **M5StickS3** | **yes, flashed and read back on this board** | USB console + `swsflash.py` | yes, address 0, full read-back | used for the first board |
| classic ESP32 (ESP-WROOM-32 DevKit, M5Stack Basic) | — | — | — | — | **none found**; usable only as a 3.3 V USB-UART bridge (EN to GND, RX0 → SWS) |
| Arduino Uno / Nano / Mega (AVR) | — | — | — | — | **none found** |

Verdict: no Arduino-AVR route. Without a StickS3, an **ESP32-C3 Super Mini** (about
3 €) with tlsr-c3-flasher is the closest ready-made option (TLSR8258, write + verify,
backup, 3.3 V, open-drain RST), but it was days old when checked. Wiring there: C3
GPIO5 → SWS, GPIO6 → RST, GND → GND, target on its own supply (no GPIO7 power, no 3V3
to J4.2). A Pico with pico-usb2swire + TlsrPgm.py is the other choice.

## Nano bridge step-by-step (tried, failed)

The plan was an Arduino Nano (CH340 clone or original FT232) as a TX-only bridge,
divider on pin 0, manual reset: the path romasku documents, with a different level and
reset. On 2026-11-27, with Hugo's CH340 Nano, the very first attempt left a blinking
LED; every later erase + write left the module dark (flash erased, image not bootable),
at 460800 and other rates, with the reset timing varied. The page cannot read back, so
the cause was never seen. Prefer the [StickS3 route](#route-that-works-m5sticks3-sws-programmer).

### Wiring

Hugo's Nano clone: CH340 (USB ID `1a86:7523`, port `/dev/cu.wchusbserial110`),
divider made of 330 Ω + 2 kΩ:

![Nano CH340 to J4 wiring](flash-with-arduino-nano.svg)

Same thing as text, with the 1.5 kΩ variant:

```
 Arduino Nano / Uno                         Board J4
 ------------------                         --------
 RESET ──┐
 GND ────┴── jumper (ATmega held in reset)
 pin 0 (RX) ──[330 Ω]──┬─────────────────── J4.3 SWS   (≈3.0 V)
                       └──[2 kΩ]── GND
   (or: pin 0 ──┬── J4.3, with 1.5 kΩ from pin 0 to GND)
 GND ────────────────────────────────────── J4.1 GND
                       manual reset wire:   J4.4 RST ─ ─ touch ─ ─ GND
 5V, 3V3, pin 1: not connected              J4.2, J4.5, J4.6: not connected
```

Board powered from its USB-C input (charger or PC port).

### Steps

1. Download the router image: `bin/router/BOARD__ZIGBEE_ZTU_2/tlc_switch-1.1.3-*.bin`
   from [romasku/tuya-zigbee-switch](https://github.com/romasku/tuya-zigbee-switch).
2. Fit the RESET–GND jumper on the Arduino, fit the divider (330 Ω + 2 kΩ as drawn, or
   1.5 kΩ from pin 0 to GND), plug the Arduino into the Mac. On macOS, CH340 and FT232 have built-in drivers on recent
   versions; the port shows as `cu.usbserial-*` (Nano) or `cu.usbmodem*` (Uno).
3. Multimeter: divider node (the wire that will go to J4.3) to GND reads
   **2.7 to 3.3 V**. Not higher. If it does, stop.
4. Power the board from USB-C. Connect Arduino GND → J4.1, then the divider node → J4.3.
   Prepare a wire on J4.4 that can touch J4.1.
5. In Chrome / Edge, open `https://pvvx.github.io/ATC_MiThermometer/USBCOMFlashTx.html`.
   Baud **1500000** (Nano) or **2000000** (Uno), ActivationTime **5 sec** or **8 sec**,
   **Open**, pick the port. Choose the `.bin` file.
6. **Erase All Flash**. When the log shows `Activate (… sec)...`, touch J4.4 to J4.1
   for about 0.5 s, release. Wait for the log to finish. This also erases the Tuya
   firmware, MAC and calibration sectors (romasku's flow does the same).
7. **Write to Flash**. Same manual reset during `Activate`. Wait for the end (about
   20 s at 1.5–2 Mbaud).
8. The page soft-resets the module at the end. The NET LED should start blinking. If
   not, unplug and replug the board's USB-C once.
9. Disconnect J4.3 first, then J4.1, then board power. Pair from Z2M / ZHA (external
   converter first in Z2M).

### If nothing happens after the write

The page cannot tell whether SWS worked. In order:

1. Redo step 7 with the manual reset a little later in the `Activate` window, or with
   ActivationTime 8 s.
2. Lower the baud: 921600 (Nano) or 115200 (Nano or Uno).
3. Check the pin 0 voltage and that the ATmega really is in reset (Arduino "L" LED
   off and not blinking).
4. Still nothing: the Arduino route is not working for this board. Use a native SWS
   programmer (StickS3 route above) or the fallback adapter.

## 3.3 V USB-UART adapter (CH340G, worked)

Hugo's adapter (Rtinle CH340G, Amazon B0B7RHPMT7) flashed the board on 2026-11-29.
Header: 5V, 3V3, TXD, RXD, GND; RTS and CTS are bare pads; a small jumper beside
the CH340 selects the logic level (ships on 5 V).

1. Move the level jumper to **3V3**. Measure TXD and the RTS pad to GND: about
   3.3 V, never 5 V.
2. Power the board from its USB-C, then wire GND → J4.1, TXD → J4.3, and optionally
   the RTS pad → J4.4. Nothing on J4.2, nothing from the adapter's 5V/3V3 pins.
3. Flash (port name from `ls /dev/cu.*`, defaults 460800 baud, 5 s activation):

```bash
python3 -I -u pcb/tools/uart-swire/uartswire.py /dev/cu.wchusbserial110 pcb/out/firmware/tlc_switch-1.1.3-ec57f81b.bin
```

4. Expect `written 182125 B in ~90 s, soft reset`. Disconnect TXD/RTS, power-cycle
   the board, NET LED blinks.

The script does what the web flasher does (RTS pulse, SWS soft reset, CPU-stop
spam, sector erase, 256-byte page writes) but waits for each UART burst to drain
before the erase and write delays, which the browser cannot guarantee. Without the
RTS wire it relies on the SWS soft reset, which works while the running firmware
leaves SWS enabled (romasku's does).

Other adapters: buy a **CH340G/CH340C or FT232RL adapter with a 3.3 V/5 V jumper
and a DTR or RTS pin** (a few euros). The web flasher pulses DTR and RTS together, so
either pin works as reset. Set it to 3.3 V, check TX idles at about 3.3 V, then wire
GND → J4.1, TX → J4.3, DTR or RTS → J4.4, nothing on J4.2, and follow the steps above
without the divider and without the manual reset. This is the path in
`pcb/README.md` and romasku's guide.

Hugo's existing **4-wire "5 V" USB-TTL cable** (GND, 5V, TX, RX): many such cables
(PL2303HX, CH340) power their chip at 3.3 V and only bring 5 V out on the red wire.
**Measure TX idle to GND first.**

- about 3.3 V: use it directly, TX → J4.3, GND → J4.1, 5V wire left free, manual reset.
  This is simpler than any Arduino.
- about 5 V: same divider idea, but the cable has no series resistor: 1 kΩ in series
  and 1.8 kΩ to GND (3.2 V).

pvvx lists PL2303HX and CH340 as working with his tools.

## Sources

- kruzio1985, SwsProgrammer (ESP32-S3 SWS master, base of the StickS3 port, commit
  `3e01e6f`): <https://github.com/kruzio1985/SwsProgrammer-N16R8>.
- M5Stack, StickS3 pin map and schematic (HAT2 header, Grove G9/G10, LCD, audio, IR
  and PMIC pins): <https://docs.m5stack.com/en/core/StickS3>.
- Arduino-ESP32 `WebServer::on(uri, method, fn)` passes the upload handler current at
  registration (`libraries/WebServer/src/WebServer.cpp`), hence the upload fix.
- romasku, *How to Flash via Wire*:
  <https://github.com/romasku/tuya-zigbee-switch/blob/main/docs/flashing/telink.md>
  (FT232RL, TX → SWS, RTS → Reset optional, 1500000 baud, Erase All then Write).
- pvvx, TLSR825x USB-COM Flash Writer (page and its JS):
  <https://pvvx.github.io/ATC_MiThermometer/USBCOMFlashTx.html> (TX-only encoding,
  baud list, `Activate()` pulses DTR+RTS then sends CPU-stop for the activation time).
- pvvx, TLSRPGM: <https://github.com/pvvx/TLSRPGM>; issue #2 on FTDI and adapter LEDs:
  <https://github.com/pvvx/TLSRPGM/issues/2>.
- pvvx, TlsrComProg825x (Python COM-port flasher, TLSR8251/8253/8258 only, default
  230400): <https://github.com/pvvx/TlsrComProg825x>.
- ESP32-C3 SWS flasher: <https://github.com/gyimesibalazs/tlsr-c3-flasher>.
- RP2040 port of pvvx's SWire programmer: <https://github.com/IsaacDynamo/pico-usb2swire>.
- STM32 Blue Pill programmer: <https://github.com/MostEmpire/telink-opensource-debugger>.
- ESP32-S3 SWS programmer: <https://github.com/kruzio1985/SwsProgrammer-N16R8>.
- WCH CH340 datasheet (rates up to 2 Mbps):
  <https://cdn.sparkfun.com/datasheets/Dev/Arduino/Other/CH340DS1.PDF>.
- ATmega16U2 usbserial baud behaviour, Arduino developers list:
  <https://groups.google.com/a/arduino.cc/g/developers/c/-AQ_7Fs0lBc>; rate from the
  ATmega16U2 datasheet (baud = 16 MHz / (8 × (UBRR + 1)) in double-speed mode).
