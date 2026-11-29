"""Flash a TLSR825x image through the SWS Programmer USB console, then read it back.

Usage: python3 -I -u swsflash.py <image.bin> [--verify-only]
Needs pyserial. Talks to an M5StickS3 running the SwsProgrammer port
(sticks3-port.patch) on /dev/cu.usbmodem*. Writes at address 0, reads the
whole image back, compares it with the file, then resets the target.

Protocol (SwsProgrammer main.cpp): "WRITE <size> 0" -> "+READY", then 512-byte
blocks, each acknowledged by "+OK <next addr hex>", then "+DONE".
"READ <addr> <len>" -> "+DATA <len>\r\n" + raw bytes. Commands end in "\r" only.
"""
import glob
import hashlib
import json
import os
import sys
import time

import serial

TOOL = "swsflash"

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

BLOCK = 512


def open_port() -> serial.Serial:
    ports = glob.glob("/dev/cu.usbmodem*")
    if not ports:
        sys.exit("no /dev/cu.usbmodem* port: plug in and switch on the StickS3")
    s = serial.Serial()
    s.port, s.baudrate, s.timeout = ports[0], 115200, 0.2
    s.dtr = False
    s.rts = False
    s.open()
    time.sleep(0.3)
    s.read(100000)
    return s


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
        progress("write", min(off + BLOCK, len(data)), len(data))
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
        progress("verify", len(out), length)
    return out


def main() -> None:
    image = open(sys.argv[1], "rb").read()
    progress("connect", 0, len(image))
    try:
        s = open_port()
        if "--verify-only" not in sys.argv:
            write(s, image)
            time.sleep(1)
        got = read_back(s, len(image))
    except BaseException as err:
        progress("failed", 0, len(image), f"{type(err).__name__}: {err}"[:120])
        raise
    bad = [i for i in range(min(len(got), len(image))) if got[i] != image[i]]
    print(f"read back {len(got)} B, sha256 image {hashlib.sha256(image).hexdigest()[:16]}"
          f" flash {hashlib.sha256(got).hexdigest()[:16]}, differing bytes: {len(bad)}")
    ok = len(got) == len(image) and not bad
    if bad:
        print("first differences:", [(hex(i), hex(image[i]), hex(got[i])) for i in bad[:10]])
    if ok:
        progress("done", len(image), len(image), f"{len(image)} B, read-back identical")
    else:
        progress("failed", len(got), len(image), f"{len(bad)} bytes differ")
    if ok:
        s.read(100000)
        s.write(b"RESET\r")
        wait_for(s, ("+OK",), 10)
        print("target reset: disconnect J4.3 / J4.4 and power-cycle the board")
    s.close()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
