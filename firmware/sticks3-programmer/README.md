# M5StickS3 as a Telink SWS programmer

`sticks3-port.patch` ports [kruzio1985/SwsProgrammer-N16R8](https://github.com/kruzio1985/SwsProgrammer-N16R8),
at commit `3e01e6f`, to the M5StickS3. It was used to flash the first rev A board and read it back.
Wiring and use: [docs/flashing.md](../../docs/flashing.md#with-an-m5sticks3).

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

## Build and load it

With [PlatformIO](https://platformio.org), from this folder:

```bash
git clone https://github.com/kruzio1985/SwsProgrammer-N16R8.git /tmp/SwsProgrammer
```

```bash
git -C /tmp/SwsProgrammer checkout 3e01e6f && git -C /tmp/SwsProgrammer apply "$PWD/sticks3-port.patch"
```

```bash
pio run -d /tmp/SwsProgrammer -e m5sticks3 -t upload
```

## Licence

The patch is a derivative work of SwsProgrammer and stays under its licence, PolyForm
Noncommercial 1.0.0 with an addendum: see [LICENSE](LICENSE). It is free for personal use but
**not for commercial use**, such as flashing boards you sell; use the USB-UART route for that.

Required Notice: Copyright Kruzio — original repository: https://github.com/kruzio1985/SwsProgrammer-N16R8
