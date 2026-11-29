"""Write a TLSR825x image over SWire with a plain USB-UART adapter (TX -> SWS).

Python port of pvvx USBCOMFlashTx.html: one UART byte per SWire bit
(0x80 = 1, 0xfe = 0), RTS pulse as hardware reset, SWS soft reset, CPU stop
spam, then sector erase + 256-byte page writes through the SPI registers.
TX only: no read-back.

Usage: python3 -I -u uartswire.py <port> <image.bin> [baud] [activate_ms]
"""
import json
import os
import sys
import time

import serial

TOOL = "uartswire"

PROGRESS_FILE = "/tmp/board-flash-progress.json"
_progress_started = time.time() * 1000


def progress(phase: str, done: int, total: int, message: str = "") -> None:
    """Rewrite PROGRESS_FILE for the Claude Code board-flash-progress mod."""
    now = time.time() * 1000
    state = {"tool": TOOL, "phase": phase, "done": done, "total": total,
             "startedAt": _progress_started, "updatedAt": now, "message": message}
    tmp = PROGRESS_FILE + ".tmp"
    try:
        with open(tmp, "w") as f:
            json.dump(state, f)
        os.replace(tmp, PROGRESS_FILE)
    except OSError:
        pass


def sws_wr_addr(addr: int, data: bytes) -> bytes:
    def bits(byte: int, first: int) -> bytes:
        out = bytearray([first])
        m = 0x80
        while m:
            out.append(0x80 if byte & m else 0xFE)
            m >>= 1
        out.append(0xFE)
        return bytes(out)

    pkt = bytearray()
    head = [0x5A, (addr >> 16) & 0xFF, (addr >> 8) & 0xFF, addr & 0xFF, 0x00]
    for n, b in enumerate(head):
        pkt += bits(b, 0x80 if n == 0 else 0xFE)
    for b in data:
        pkt += bits(b, 0xFE)
    pkt += bytes([0x80] * 9 + [0xFE])  # swire stop cmd
    return bytes(pkt)


class Swire:
    def __init__(self, port: str, baud: int):
        self.s = serial.Serial()
        self.s.port, self.s.baudrate = port, baud
        self.s.dtr = False
        self.s.rts = False
        self.s.open()

    def w(self, addr: int, data: bytes) -> None:
        self.s.write(sws_wr_addr(addr, data))

    def sync(self, ms: float = 0) -> None:
        self.s.flush()
        if ms:
            time.sleep(ms / 1000)

    def flash_cmd(self, cmd: int) -> None:
        self.w(0x0D, b"\x00")
        self.w(0x0C, bytes([cmd, 0x01]))

    def write_status(self, value: int) -> None:
        self.flash_cmd(0x06)
        self.w(0x0D, b"\x00")
        self.w(0x0C, b"\x01")
        self.w(0x0C, bytes([value, 0x01]))
        self.sync(3)

    def sector_erase(self, addr: int) -> None:
        self.flash_cmd(0x06)
        self.w(0x0D, b"\x00")
        self.w(0x0C, b"\x20")
        self.w(0x0C, bytes([(addr >> 16) & 0xFF]))
        self.w(0x0C, bytes([(addr >> 8) & 0xFF]))
        self.w(0x0C, bytes([addr & 0xFF, 0x01]))
        self.sync(300)

    def write_page(self, addr: int, data: bytes) -> None:
        self.flash_cmd(0x06)
        self.w(0x0D, b"\x00")
        blk = bytes([0x02, (addr >> 16) & 0xFF, (addr >> 8) & 0xFF, addr & 0xFF]) + data
        self.w(0x00B3, b"\x80")  # fifo mode
        self.w(0x0C, blk)
        self.w(0x00B3, b"\x00")
        self.w(0x0D, b"\x01")
        self.sync(10)

    def soft_reset(self) -> None:
        self.w(0x006F, b"\x20")
        self.sync()

    def activate(self, ms: int) -> None:
        stop = sws_wr_addr(0x0602, b"\x05")
        print("RTS reset pulse 100 ms")
        self.s.rts = True
        time.sleep(0.1)
        self.s.rts = False
        self.soft_reset()
        print(f"activate {ms} ms (CPU stop spam)")
        end = time.time() + ms / 1000
        while time.time() < end:
            self.s.write(stop)
        self.w(0x00B2, bytes([55]))  # SWS speed
        self.s.write(stop)
        self.flash_cmd(0xAB)  # flash wake-up
        self.sync()


def main() -> None:
    port, path = sys.argv[1], sys.argv[2]
    baud = int(sys.argv[3]) if len(sys.argv) > 3 else 460800
    act = int(sys.argv[4]) if len(sys.argv) > 4 else 5000
    image = open(path, "rb").read()
    if image[8:12] != b"KNLT":
        sys.exit("not a Telink image (no KNLT at offset 8)")
    progress("activate", 0, len(image))
    try:
        sw = Swire(port, baud)
        t0 = time.time()
        sw.activate(act)
        sw.write_status(0)
        sw.write_status(0)
        for addr in range(0, len(image), 256):
            if addr & 0xFFF == 0:
                sw.sector_erase(addr)
                print(f"  0x{addr:06x}/{len(image):06x}  {time.time() - t0:5.1f} s")
                progress("write", addr, len(image))
            sw.write_page(addr, image[addr:addr + 256])
        print(f"written {len(image)} B in {time.time() - t0:.1f} s, soft reset")
        sw.soft_reset()
        sw.s.close()
    except BaseException as err:
        progress("failed", 0, len(image), f"{type(err).__name__}: {err}"[:120])
        raise
    progress("done", len(image), len(image), f"{len(image)} B written, no read-back")


if __name__ == "__main__":
    main()
