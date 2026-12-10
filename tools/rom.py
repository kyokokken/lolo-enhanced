"""Checks that a file is the Adventures of Lolo (USA) ROM this patch is made for."""

from __future__ import annotations

import hashlib
import zlib
from dataclasses import dataclass
from pathlib import Path

ROM_SIZE = 16 + 65536
BODY_SHA1 = "adfe24b8cfb6411ddea238058d027ec0458fa3c4"
BODY_CRC32 = 0x71BF075F
HEADERS: dict[str, bytes] = {
    "nes2": bytes.fromhex("4E45531A020410085000000000000001"),
    "ines1": bytes.fromhex("4E45531A020410000000000000000000"),
}
FILE_CRC32: dict[str, int] = {"nes2": 0x3D59CDDD, "ines1": 0xD9C4CBF7}

_WANTED = (
    f"Adventures of Lolo (USA), {ROM_SIZE} bytes with header, "
    f"CRC32 without header {BODY_CRC32:08x}"
)


class RomError(Exception):
    pass


@dataclass(frozen=True)
class SourceRom:
    header: bytes
    body: bytes
    header_kind: str


def load_source_rom(path: Path) -> SourceRom:
    data = Path(path).read_bytes()
    if len(data) == ROM_SIZE - 16:
        raise RomError(f"{path}: no iNES header (16 bytes missing); this patch needs {_WANTED}")
    if len(data) != ROM_SIZE:
        raise RomError(f"{path}: {len(data)} bytes, expected {ROM_SIZE}; this patch needs {_WANTED}")
    header, body = data[:16], data[16:]
    if hashlib.sha1(body).hexdigest() != BODY_SHA1:
        raise RomError(
            f"{path}: CRC32 without header is {zlib.crc32(body):08x}, not {BODY_CRC32:08x}; "
            f"this patch needs {_WANTED}"
        )
    for kind, known in HEADERS.items():
        if header == known:
            return SourceRom(header=header, body=body, header_kind=kind)
    raise RomError(
        f"{path}: the content is right but the header {header.hex(' ')} is not one of the "
        f"two supported ones (NES 2.0 or plain iNES 1.0); see the README"
    )


def body_offset(cpu_addr: int) -> int:
    """Offset in the 64 KB body of a CPU address in the fixed 32 KB program ($8000-$FFFF)."""
    if not 0x8000 <= cpu_addr <= 0xFFFF:
        raise ValueError(f"${cpu_addr:04X} is not in the program ($8000-$FFFF)")
    return cpu_addr - 0x8000
