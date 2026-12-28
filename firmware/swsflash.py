# SPDX-License-Identifier: MIT
"""Flashes a TLSR825x image through the M5StickS3 SWS programmer, then reads it back.

Usage: python3 firmware/swsflash.py <image.bin> [--verify-only] [--port PORT]
Writes at address 0, reads the whole image back, compares it with the file, then
resets the target. The StickS3 runs the port in firmware/sticks3-programmer.

Protocol: "WRITE <size> 0" -> "+READY", then 512-byte blocks, each acknowledged by
"+OK <next address>", then "+DONE". "READ <address> <length>" -> "+DATA <length>" and
raw bytes. Commands end in "\\r" only.
"""

import argparse
import hashlib
import sys
import time
from pathlib import Path

import serial

from progress import Progress
from sws_console import open_console

progress = Progress("swsflash")
BLOCK = 512


def read_line(s: serial.Serial, timeout: float) -> str:
    end = time.time() + timeout
    buf = b""
    while time.time() < end:
        c = s.read(1)
        if not c:
            continue
        if c == b"\n":
            return buf.decode(errors="replace").strip()
        buf += c
    raise TimeoutError(f"no line within {timeout}s (got {buf!r})")


def wait_for(s: serial.Serial, prefixes: tuple, timeout: float) -> str:
    end = time.time() + timeout
    while time.time() < end:
        line = read_line(s, max(0.5, end - time.time()))
        if line:
            print("  <", line)
        if line.startswith("-ERR"):
            raise RuntimeError(line)
        if line.startswith(prefixes):
            return line
    raise TimeoutError(f"none of {prefixes} within {timeout}s")


def write(s: serial.Serial, data: bytes) -> None:
    # "\r" only: the console dispatches on "\r" and a trailing "\n" would be
    # taken as the first byte of the image (shifting it by one in flash).
    s.write(f"WRITE {len(data)} 0\r".encode())
    wait_for(s, ("+READY",), 30)
    t0 = time.time()
    for off in range(0, len(data), BLOCK):
        # The ESP32-S3 USB CDC RX buffer is small and drops bursts: trickle it.
        block = data[off:off + BLOCK]
        for i in range(0, len(block), 64):
            s.write(block[i:i + 64])
            s.flush()
            time.sleep(0.003)
        line = wait_for(s, ("+OK",), 60) if off + BLOCK < len(data) else wait_for(s, ("+DONE",), 60)
        progress.report("write", min(off + BLOCK, len(data)), len(data))
        if off % (BLOCK * 32) == 0:
            print(f"  {off + BLOCK:>7}/{len(data)} B  {time.time() - t0:5.1f} s  ({line})")
    print(f"write done in {time.time() - t0:.1f} s")


def read_back(s: serial.Serial, length: int) -> bytes:
    s.read(100000)
    s.write(f"READ 0 {length}\r".encode())
    wait_for(s, ("+DATA",), 30)
    out = b""
    end = time.time() + 600
    while len(out) < length and time.time() < end:
        out += s.read(min(4096, length - len(out)))
        progress.report("verify", len(out), length)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("image", type=Path)
    parser.add_argument("--verify-only", action="store_true", help="only read back and compare")
    parser.add_argument("--port", help="serial port (default: the only ESP32-S3 USB port)")
    options = parser.parse_args()
    image = options.image.read_bytes()
    progress.report("connect", 0, len(image))
    try:
        s = open_console(options.port)
        if not options.verify_only:
            write(s, image)
            time.sleep(1)
        got = read_back(s, len(image))
    except BaseException as err:
        progress.report("failed", 0, len(image), f"{type(err).__name__}: {err}"[:120])
        raise
    bad = [i for i in range(min(len(got), len(image))) if got[i] != image[i]]
    print(f"read back {len(got)} B, sha256 image {hashlib.sha256(image).hexdigest()[:16]}"
          f" flash {hashlib.sha256(got).hexdigest()[:16]}, differing bytes: {len(bad)}")
    ok = len(got) == len(image) and not bad
    if bad:
        print("first differences:", [(hex(i), hex(image[i]), hex(got[i])) for i in bad[:10]])
    if ok:
        progress.report("done", len(image), len(image), f"{len(image)} B, read-back identical")
    else:
        progress.report("failed", len(got), len(image), f"{len(bad)} bytes differ")
    if ok:
        s.read(100000)
        s.write(b"RESET\r")
        wait_for(s, ("+OK",), 10)
        print("target reset: disconnect J4.3 / J4.4 and power-cycle the board")
    s.close()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
