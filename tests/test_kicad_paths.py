# SPDX-License-Identifier: MIT
from pathlib import Path

import pytest

import kicad_paths


@pytest.fixture(autouse=True)
def no_overrides(monkeypatch):
    for variable in ("KICAD_APP", "KICAD_SHARE", "KICAD_CLI", "KICAD_PYTHON"):
        monkeypatch.delenv(variable, raising=False)


def test_explicit_path_wins(monkeypatch):
    monkeypatch.setenv("KICAD_CLI", "/opt/kicad-cli")
    assert kicad_paths.kicad_cli() == Path("/opt/kicad-cli")


def test_mac_app_layout(monkeypatch):
    monkeypatch.setenv("KICAD_APP", "/Apps/KiCad.app")
    assert kicad_paths.kicad_share() == Path("/Apps/KiCad.app/Contents/SharedSupport")


def test_linux_layout(monkeypatch):
    monkeypatch.setattr(kicad_paths, "MAC_APPS", ())
    assert kicad_paths.kicad_share() == Path("/usr/share/kicad")
