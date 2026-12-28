# SPDX-License-Identifier: MIT
import pytest

import fetch
import uartswire

ONE, ZERO = 0x80, 0xFE


def decode(frame, start):
    bits = frame[start + 1:start + 9]
    assert set(bits) <= {ONE, ZERO}
    return sum(1 << (7 - i) for i, bit in enumerate(bits) if bit == ONE)


def test_sws_frame_carries_start_code_address_and_data():
    frame = uartswire.sws_wr_addr(0x123456, b"\xa5\x00")
    assert [decode(frame, i) for i in range(0, 70, 10)] == [0x5A, 0x12, 0x34, 0x56, 0x00, 0xA5, 0x00]


def test_sws_frame_marks_the_command_and_ends_with_a_stop():
    frame = uartswire.sws_wr_addr(0x0602, b"\x05")
    assert frame[0] == ONE and frame[10] == ZERO
    assert frame[-10:] == bytes([ONE] * 9 + [ZERO])


@pytest.mark.parametrize(("image", "expected"), [(b"\0" * 8 + b"KNLT", True), (b"\0" * 12, False), (b"", False)])
def test_only_telink_images_are_accepted(image, expected):
    assert uartswire.is_telink_image(image) is expected


def test_a_corrupted_download_is_refused():
    assert not fetch.is_expected(b"not the firmware")
