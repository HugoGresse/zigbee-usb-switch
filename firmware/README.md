# Firmware tools

The board runs the prebuilt router image of
[romasku/tuya-zigbee-switch](https://github.com/romasku/tuya-zigbee-switch), unmodified. This
folder holds what is needed to put it on a board; the guide is [docs/flashing.md](../docs/flashing.md).

| Path | Content |
| --- | --- |
| `fetch.py` | downloads the image from a pinned upstream commit and checks its SHA-256 |
| `uartswire.py` | flashes through a 3.3 V USB-UART adapter, no read-back |
| `swsflash.py`, `swscmd.py` | flash and compare, or send commands, through an M5StickS3 |
| `sticks3-programmer/` | the M5StickS3's own firmware, as a patch to an upstream project |

Set `FLASH_PROGRESS_FILE` to a path to have the flashing scripts write their progress there as JSON.
