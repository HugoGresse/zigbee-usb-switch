# SPDX-License-Identifier: MIT
"""Flashes a TLSR825x image over SWS with a plain 3.3 V USB-UART adapter (TX -> SWS).

Usage: python3 firmware/uartswire.py <port> <image.bin> [baud] [activation_ms]
Python port of pvvx's USBCOMFlashTx.html: one UART byte per SWS bit (0x80 = 1, 0xfe = 0),
RTS pulse as hardware reset, SWS soft reset, repeated CPU stop, then sector erases and
256-byte page writes through the SPI registers. Transmit only: nothing is read back.
"""

import argparse
import sys
import time
from pathlib import Path

import serial

from progress import Progress

progress = Progress("uartswire")
IMAGE_MAGIC = b"KNLT"


def is_telink_image(image: bytes) -> bool:
    return image[8:12] == IMAGE_MAGIC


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
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("port")
    parser.add_argument("image", type=Path)
    parser.add_argument("baud", type=int, nargs="?", default=460800)
    parser.add_argument("activation_ms", type=int, nargs="?", default=5000)
    options = parser.parse_args()
    image = options.image.read_bytes()
    if not is_telink_image(image):
        sys.exit("not a Telink image (no KNLT at offset 8)")
    progress.report("activate", 0, len(image))
    try:
        sw = Swire(options.port, options.baud)
        t0 = time.time()
        sw.activate(options.activation_ms)
        sw.write_status(0)
        sw.write_status(0)
        for addr in range(0, len(image), 256):
            if addr & 0xFFF == 0:
                sw.sector_erase(addr)
                print(f"  0x{addr:06x}/{len(image):06x}  {time.time() - t0:5.1f} s")
                progress.report("write", addr, len(image))
            sw.write_page(addr, image[addr:addr + 256])
        print(f"written {len(image)} B in {time.time() - t0:.1f} s, soft reset")
        sw.soft_reset()
        sw.s.close()
    except BaseException as err:
        progress.report("failed", 0, len(image), f"{type(err).__name__}: {err}"[:120])
        raise
    progress.report("done", len(image), len(image), f"{len(image)} B written, no read-back")


if __name__ == "__main__":
    main()
