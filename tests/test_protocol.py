"""Pure-Python unit tests for the LOY SPACE BLE protocol."""

from __future__ import annotations

import pytest

from custom_components.loy_backpack import protocol


def test_build_packet_header_length_and_checksum():
    payload = b"\x01\x02\x03"
    pkt = protocol.build_packet(payload)
    assert pkt[:4] == protocol.HEADER
    assert pkt[4] == len(payload) + 1
    assert pkt[5:-2] == payload
    expected_checksum = sum(pkt[:-2]) & 0xFFFF
    assert pkt[-2] == (expected_checksum & 0xFF)
    assert pkt[-1] == (expected_checksum >> 8)


def test_static_commands_valid():
    for cmd in (protocol.READY, protocol.CLEAR, protocol.FINALIZE):
        assert cmd.startswith(protocol.HEADER)
        checksum = sum(cmd[:-2]) & 0xFFFF
        assert cmd[-2:] == bytes([checksum & 0xFF, checksum >> 8])
    assert protocol.READY != protocol.CLEAR
    assert protocol.READY != protocol.FINALIZE


def test_build_image_packets_padding_and_chunking():
    gif = b"GIF89a" + b"\x42" * (protocol.CHUNK_SIZE + 10)
    packets = protocol.build_image_packets(gif)
    assert len(packets) == 2
    for pkt in packets:
        assert pkt.startswith(protocol.HEADER)
        checksum = sum(pkt[:-2]) & 0xFFFF
        assert pkt[-2:] == bytes([checksum & 0xFF, checksum >> 8])
    # Second chunk is zero-padded to CHUNK_SIZE
    assert len(packets[0]) == len(packets[1])


def test_build_image_packets_empty_raises():
    with pytest.raises(ValueError, match="GIF vide"):
        protocol.build_image_packets(b"")


def test_build_image_packets_oversize_raises():
    oversize = b"\x00" * (protocol.MAX_GIF_BYTES + 1)
    with pytest.raises(ValueError, match="trop lourd"):
        protocol.build_image_packets(oversize)


def test_build_image_chunk_bounds():
    with pytest.raises(ValueError):
        protocol.build_image_chunk(-1, b"abc", 1)
    with pytest.raises(ValueError):
        protocol.build_image_chunk(protocol.MAX_CHUNKS, b"abc", protocol.MAX_CHUNKS)
    with pytest.raises(ValueError):
        protocol.build_image_chunk(0, b"abc", 0)
    with pytest.raises(ValueError):
        protocol.build_image_chunk(0, b"abc", protocol.MAX_CHUNKS + 1)


def test_parse_response_valid_and_invalid():
    raw = bytes.fromhex("aa55ffff07123400818200") + b"\x00\x00"
    assert protocol.parse_response(raw) == (0x1234, protocol.STATUS_OK)
    raw_err = bytes.fromhex("aa55ffff07000100818209")
    assert protocol.parse_response(raw_err) == (0x0001, 0x09)
    # Écho de la commande finale : ce n'est pas un refus (0x36 vient de la commande 3603).
    assert protocol.parse_response(protocol.FINALIZE) is None
    assert protocol.parse_response(b"") is None
    assert protocol.parse_response(b"\x00" * 12) is None
    assert protocol.parse_response(bytes.fromhex("aa55ffff")) is None
