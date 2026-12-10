import hashlib
import zlib

import pytest

from tools.rom import HEADERS, RomError, body_offset, load_source_rom


def test_accepts_the_known_rom(source_rom_path):
    rom = load_source_rom(source_rom_path)
    assert rom.header_kind == "nes2"
    assert len(rom.body) == 65536
    assert hashlib.sha1(rom.body).hexdigest() == "adfe24b8cfb6411ddea238058d027ec0458fa3c4"
    assert rom.header == source_rom_path.read_bytes()[:16]


def test_accepts_ines1_header(tmp_path, source_rom_path):
    p = tmp_path / "i.nes"
    p.write_bytes(HEADERS["ines1"] + source_rom_path.read_bytes()[16:])
    assert load_source_rom(p).header_kind == "ines1"
    assert zlib.crc32(p.read_bytes()) == 0xD9C4CBF7


def test_nes2_file_crc(source_rom_path):
    assert zlib.crc32(source_rom_path.read_bytes()) == 0x3D59CDDD
    assert HEADERS["nes2"] == source_rom_path.read_bytes()[:16]


def test_rejects_wrong_body(tmp_path, source_rom_path):
    data = bytearray(source_rom_path.read_bytes())
    data[0x1000] ^= 0xFF
    p = tmp_path / "bad.nes"
    p.write_bytes(bytes(data))
    with pytest.raises(RomError, match="71bf075f"):
        load_source_rom(p)


def test_rejects_truncated(tmp_path, source_rom_path):
    p = tmp_path / "short.nes"
    p.write_bytes(source_rom_path.read_bytes()[:40000])
    with pytest.raises(RomError, match="65552"):
        load_source_rom(p)


def test_rejects_unknown_header(tmp_path, source_rom_path):
    data = bytearray(source_rom_path.read_bytes())
    data[7:16] = b"DiskDude!"
    p = tmp_path / "dd.nes"
    p.write_bytes(bytes(data))
    with pytest.raises(RomError, match="header"):
        load_source_rom(p)


def test_rejects_headerless(tmp_path, source_rom_path):
    p = tmp_path / "raw.nes"
    p.write_bytes(source_rom_path.read_bytes()[16:])
    with pytest.raises(RomError, match="header"):
        load_source_rom(p)


def test_body_offset():
    assert body_offset(0x8000) == 0
    assert body_offset(0xFFFF) == 0x7FFF
    with pytest.raises(ValueError):
        body_offset(0x7FFF)
    with pytest.raises(ValueError):
        body_offset(0x10000)
