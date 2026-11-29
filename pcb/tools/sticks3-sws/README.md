# M5StickS3 as a Telink SWS programmer

Files used to flash the ZTU module on this board with an M5StickS3. The full
procedure is in [`../../docs/flash-with-arduino.md`](../../docs/flash-with-arduino.md).

| File | What |
| --- | --- |
| `sticks3-port.patch` | port of [kruzio1985/SwsProgrammer-N16R8](https://github.com/kruzio1985/SwsProgrammer-N16R8) at commit `3e01e6f` to the M5StickS3 |
| `swsflash.py` | writes a `.bin` at address 0 over the StickS3 USB console, reads the whole image back, compares, resets the target |
| `swscmd.py` | sends console commands (`SWSTEST`, `STAT`, `RDHEX 0 32`, …) without resetting the StickS3 |

What the patch changes:

- SWS on **G5**, RST on **G6** (HAT2 header); every other function moved to free
  pins (G1–G4, G7–G10), SD and SPI flash no longer started at boot (their pins
  are the StickS3 buttons, audio and LCD);
- board file for the ESP32-S3-PICO-1-N8R8 (8 MB flash, 8 MB octal PSRAM),
  console on the native USB-C (`ARDUINO_USB_CDC_ON_BOOT`);
- **interrupts masked per SWS byte**: without it about 1 % of bytes read back
  with bit 0 wrong, so every write failed its read-back check;
- **USB RX buffer 4 KB** (256 B by default, a `WRITE` block is 512 B);
- upload handler registered before the web routes (web uploads all failed with
  `-ERR brak pliku`).

Build and flash the StickS3 (PlatformIO):

```bash
git clone https://github.com/kruzio1985/SwsProgrammer-N16R8.git
```

```bash
cd SwsProgrammer-N16R8 && git checkout 3e01e6f && git apply ../sticks3-port.patch
```

```bash
pio run -e m5sticks3 -t upload --upload-port /dev/cu.usbmodem1101
```

Upstream licence: PolyForm Noncommercial 1.0.0 (personal use is fine).
