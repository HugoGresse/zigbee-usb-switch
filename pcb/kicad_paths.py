# SPDX-License-Identifier: MIT
"""Locates KiCad on macOS and Linux.

KICAD_APP, KICAD_SHARE, KICAD_CLI and KICAD_PYTHON override the lookup. This file is also
imported by the Python bundled with KiCad (3.9 on macOS): keep the syntax compatible.
Run it to print the paths as shell assignments: eval "$(python3 kicad_paths.py)"
"""

import os
import shutil
from pathlib import Path

MAC_APPS = (Path("/Applications/KiCad/KiCad.app"), Path.home() / "Applications/KiCad/KiCad.app")


def mac_app():
    override = os.environ.get("KICAD_APP")
    if override:
        return Path(override)
    return next((app for app in MAC_APPS if app.exists()), None)


def locate(variable, in_mac_app, on_linux):
    override = os.environ.get(variable)
    if override:
        return Path(override)
    app = mac_app()
    return app / in_mac_app if app else Path(on_linux)


def kicad_share():
    return locate("KICAD_SHARE", "Contents/SharedSupport", "/usr/share/kicad")


def kicad_cli():
    return locate("KICAD_CLI", "Contents/MacOS/kicad-cli", shutil.which("kicad-cli") or "kicad-cli")


def kicad_python():
    """A Python that can import pcbnew: KiCad's own on macOS, the system one on Linux."""
    return locate("KICAD_PYTHON", "Contents/Frameworks/Python.framework/Versions/Current/bin/python3",
                  "/usr/bin/python3")


if __name__ == "__main__":
    print(f'KICAD_SHARE="{kicad_share()}"\nKICAD_CLI="{kicad_cli()}"\nKICAD_PYTHON="{kicad_python()}"')
