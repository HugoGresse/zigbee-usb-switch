# SPDX-License-Identifier: MIT
import zipfile

import pytest

import verify

GERBER = (b"%TF.CreationDate,2026-11-14T15:49:19+01:00*%\n"
          b"G04 Created by KiCad (PCBNEW 10.0.7) date 2026-11-14 15:49:19*\nX100Y200D03*\n")


@pytest.fixture
def two_builds(tmp_path):
    folders = tmp_path / "committed", tmp_path / "rebuilt"
    for folder in folders:
        (folder / verify.FAB).mkdir(parents=True)
        for path in verify.SAME_BYTES:
            (folder / path).write_text("content")
        write_gerber(folder, GERBER)
    return folders


def write_gerber(folder, content):
    with zipfile.ZipFile(folder / verify.GERBER_ZIP, "w") as archive:
        archive.writestr("board.gtl", content)


def test_a_new_date_is_not_a_difference(two_builds):
    write_gerber(two_builds[1], GERBER.replace(b"2026-11-14", b"2027-01-02"))
    assert verify.differences(*two_builds) == []


def test_moved_copper_is_a_difference(two_builds):
    write_gerber(two_builds[1], GERBER.replace(b"X100", b"X101"))
    assert verify.differences(*two_builds) == ["board.gtl"]


def test_a_changed_bom_is_a_difference(two_builds):
    bom = verify.FAB / "zbusb-rev-a-bom.csv"
    (two_builds[1] / bom).write_text("other part")
    assert verify.differences(*two_builds) == [str(bom)]


def test_open_connections_and_errors_are_problems_but_warnings_are_not():
    report = {"violations": [{"severity": "warning"}, {"severity": "error"}], "unconnected_items": [{}]}
    assert len(verify.drc_problems(report)) == 2
