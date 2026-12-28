# SPDX-License-Identifier: MIT
"""USB console of the M5StickS3 SWS programmer (firmware/sticks3-programmer)."""

import sys
import time

import serial
from serial.tools import list_ports

ESPRESSIF_USB = 0x303A


def find_port():
    ports = [port.device for port in list_ports.comports() if port.vid == ESPRESSIF_USB]
    if len(ports) != 1:
        sys.exit(f"expected one ESP32-S3 USB port, found {ports or 'none'}: "
                 "plug in and switch on the StickS3, or pass --port")
    return ports[0]


def open_console(port=None):
    """Opens the port with DTR and RTS released, so that the StickS3 is not reset."""
    console = serial.Serial()
    console.port, console.baudrate, console.timeout = port or find_port(), 115200, 0.2
    console.dtr = False
    console.rts = False
    console.open()
    time.sleep(0.3)
    console.read(100000)
    return console
