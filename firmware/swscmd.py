# SPDX-License-Identifier: MIT
"""Sends console commands to the M5StickS3 SWS programmer and prints the answers.

Usage: python3 firmware/swscmd.py [--port PORT] SWSTEST STAT "RDHEX 0 32"
"""

import argparse
import time

from sws_console import open_console

ANSWER_TIMEOUT = 60
QUIET_AFTER_ANSWER = 1.5


def ask(console, command):
    console.write(command.encode() + b"\r")
    answer, started, last = b"", time.time(), time.time()
    while time.time() - started < ANSWER_TIMEOUT:
        chunk = console.read(4000)
        if chunk:
            answer += chunk
            last = time.time()
        elif answer and time.time() - last > QUIET_AFTER_ANSWER:
            break
    return answer.decode(errors="replace")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", help="serial port (default: the only ESP32-S3 USB port)")
    parser.add_argument("commands", nargs="+")
    options = parser.parse_args()
    console = open_console(options.port)
    for command in options.commands:
        print(f"> {command}\n{ask(console, command)}")
    console.close()


if __name__ == "__main__":
    main()
