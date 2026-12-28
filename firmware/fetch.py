# SPDX-License-Identifier: MIT
"""Downloads the firmware image the rev A boards were flashed with and checks its SHA-256.

The image comes from romasku/tuya-zigbee-switch, pinned to one commit; it is not
redistributed here. Usage: python3 firmware/fetch.py
"""

import hashlib
import ssl
import sys
import urllib.request
from pathlib import Path

import certifi

COMMIT = "37f72be3501cc5f691f857dfa6dc6e52a7c39e51"
NAME = "tlc_switch-1.1.3-ec57f81b.bin"
URL = f"https://raw.githubusercontent.com/romasku/tuya-zigbee-switch/{COMMIT}/bin/router/BOARD__ZIGBEE_ZTU_2/{NAME}"
SHA256 = "0f0f04df4241d0f6ef5c18a7dad5fff8037fbba25796187d4d73b7595fdc2ab2"
IMAGE = Path(__file__).parent / "images" / NAME


def is_expected(content):
    return hashlib.sha256(content).hexdigest() == SHA256


def main():
    if IMAGE.exists() and is_expected(IMAGE.read_bytes()):
        print(f"{IMAGE} already downloaded, SHA-256 OK")
        return
    tls = ssl.create_default_context(cafile=certifi.where())
    with urllib.request.urlopen(URL, timeout=60, context=tls) as response:
        content = response.read()
    if not is_expected(content):
        sys.exit(f"SHA-256 mismatch: got {hashlib.sha256(content).hexdigest()}, expected {SHA256}")
    IMAGE.parent.mkdir(exist_ok=True)
    IMAGE.write_bytes(content)
    print(f"{IMAGE}: {len(content)} bytes, SHA-256 OK")


if __name__ == "__main__":
    main()
