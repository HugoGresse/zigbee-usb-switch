"""Send console commands to the SWS Programmer on an M5StickS3 over USB CDC.

Usage: python3 -I swscmd.py "SWSTEST" "STAT" "RDHEX 0 32"
Opens the port with DTR/RTS released so the StickS3 is not reset. Needs pyserial.
"""
import glob
import sys
import time

import serial

ports = glob.glob("/dev/cu.usbmodem*")
if not ports:
    sys.exit("no /dev/cu.usbmodem* port: plug in and switch on the StickS3")
s = serial.Serial()
s.port, s.baudrate, s.timeout = ports[0], 115200, 0.2
s.dtr = False
s.rts = False
s.open()
time.sleep(0.3)
s.read(50000)
for cmd in sys.argv[1:]:
    s.write(cmd.encode() + b"\r")
    out, t, last = b"", time.time(), time.time()
    while time.time() - t < 60:
        chunk = s.read(4000)
        if chunk:
            out += chunk
            last = time.time()
        elif out and time.time() - last > 1.5:
            break
    print(f"> {cmd}\n{out.decode(errors='replace')}")
s.close()
