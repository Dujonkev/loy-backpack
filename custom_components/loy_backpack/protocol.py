"""Protocole BLE des sacs à dos LED « LOY SPACE » (Shenzhen Yanse Technology).

Protocole de la famille « aa55ffff » (même famille que les matrices ATOTOZONE).
Chaque trame : aa55ffff <len> <data...> <checksum_lo> <checksum_hi>
  - len = len(data) + 1
  - checksum = somme de tous les octets (en-tête compris) modulo 65536, en little-endian

Envoi d'une image :
  1. READY
  2. le GIF découpé en blocs de 196 octets, un paquet par bloc (on attend l'ACK)
  3. FINALIZE
"""

from __future__ import annotations

HEADER = bytes.fromhex("aa55ffff")
CHUNK_SIZE = 196
MAX_CHUNKS = 255  # l'index de bloc tient sur un octet
MAX_GIF_BYTES = CHUNK_SIZE * MAX_CHUNKS

_IMAGE_SEQ = bytes.fromhex("c1020901010c01000d01000e0100140301090a11040001000a1207")
_IMAGE_SEQ2 = bytes.fromhex("c4000013")
_PAYLOAD_MARKER = bytes.fromhex("81c4")

STATUS_OK = 0x00
STATUS_TEXT = {
    0x00: "OK",
    0x03: "format invalide",
    0x09: "nombre de blocs incorrect",
}


def build_packet(data: bytes) -> bytes:
    """Encapsule des données dans une trame aa55ffff avec somme de contrôle."""
    raw = HEADER + bytes([len(data) + 1]) + data
    total = sum(raw) & 0xFFFF
    return raw + bytes([total & 0xFF, total >> 8])


def build_command(cmd_id: int, sub_cmd: int, args: bytes = b"") -> bytes:
    """Construit une commande simple."""
    data = cmd_id.to_bytes(2, "big") + b"\x00\xc1\x02" + sub_cmd.to_bytes(2, "big") + args
    return build_packet(data)


READY = build_command(0x0009, 0x0802, b"\x00\x00")
CLEAR = build_command(0x0009, 0x0802, b"\x00\xff")
FINALIZE = build_command(0x000F, 0x3603, b"\x01\x00\x00")


def build_image_chunk(index: int, chunk: bytes, total: int) -> bytes:
    """Construit le paquet d'un bloc de GIF (complété à 196 octets)."""
    if not 0 <= index < MAX_CHUNKS or not 0 < total <= MAX_CHUNKS:
        raise ValueError("Image trop grande pour le sac")
    idx = bytes([0x00, index, 0x00])
    payload = chunk[:CHUNK_SIZE].ljust(CHUNK_SIZE, b"\x00")
    data = idx + _IMAGE_SEQ + bytes([total]) + idx + _IMAGE_SEQ2 + _PAYLOAD_MARKER + payload
    return build_packet(data)


def build_image_packets(gif: bytes) -> list[bytes]:
    """Découpe un GIF en paquets prêts à envoyer (sans READY / FINALIZE)."""
    if not gif:
        raise ValueError("GIF vide")
    total = (len(gif) + CHUNK_SIZE - 1) // CHUNK_SIZE
    if total > MAX_CHUNKS:
        raise ValueError(f"GIF trop lourd ({len(gif)} octets, maximum {MAX_GIF_BYTES})")
    return [
        build_image_chunk(i, gif[i * CHUNK_SIZE : (i + 1) * CHUNK_SIZE], total)
        for i in range(total)
    ]


def parse_response(data: bytes | bytearray) -> tuple[int, int] | None:
    """Décode un accusé de réception : (écho, statut) ou None.

    Seules les trames marquées 0x81 portent un statut. Le sac renvoie aussi des trames
    « c1 02 » qui répètent une commande : leur 11e octet n'est pas un code d'erreur.
    """
    if len(data) >= 11 and data[0] == 0xAA and data[1] == 0x55 and data[8] == 0x81:
        return (data[5] << 8) | data[6], data[10]
    return None
