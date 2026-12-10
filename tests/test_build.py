import os

import pytest

from tools import bps
from tools.areas import Area
from tools.build import BuildError, _check_changes, build
from tools.rom import HEADERS, body_offset


def _asm(tmp_path, text):
    d = tmp_path / "asm"
    d.mkdir(exist_ok=True)
    (d / "main.s").write_text(text)
    return d


def test_empty_build_is_identity(tmp_path, source_rom_path):
    source = source_rom_path.read_bytes()
    res = build(source_rom_path, _asm(tmp_path, "; nothing\n"), tmp_path / "out", areas=())
    assert res.rom.read_bytes() == source
    assert res.changed == []
    assert bps.decode(source, res.patches["nes2"].read_bytes()) == source
    ines1 = HEADERS["ines1"] + source[16:]
    assert bps.decode(ines1, res.patches["ines1"].read_bytes()) == ines1


def test_byte_in_free_area(tmp_path, source_rom_path):
    area = Area("T", 0x87CD, 4, "free")
    res = build(source_rom_path, _asm(tmp_path, '.segment "T"\n  lda #$00\n'), tmp_path / "out", areas=(area,))
    source, out = source_rom_path.read_bytes(), res.rom.read_bytes()
    diff = [i for i in range(len(source)) if source[i] != out[i]]
    assert diff == [16 + body_offset(0x87CD), 16 + body_offset(0x87CE)]
    assert out[16 + body_offset(0x87CD):][:4] == b"\xA9\x00\xFF\xFF"
    assert res.changed == [(0x87CD, 2)]


def test_hook_must_fill_exactly(tmp_path, source_rom_path):
    area = Area("H", 0x8000, 3, "hook")
    with pytest.raises(BuildError, match="hook H: 2 of 3 bytes"):
        build(source_rom_path, _asm(tmp_path, '.segment "H"\n  lda #$00\n'), tmp_path / "out", areas=(area,))


def test_free_area_must_be_free_in_original(tmp_path, source_rom_path):
    area = Area("T", 0x8000, 4, "free")  # $8000 holds code, not $FF
    with pytest.raises(BuildError, match=r"free area T .*\$8000"):
        build(source_rom_path, _asm(tmp_path, '.segment "T"\n  nop\n'), tmp_path / "out", areas=(area,))


def test_rejects_change_outside_areas():
    source = bytes(64) + b"\xFF" * 64
    patched = bytearray(source)
    patched[3] = 1
    with pytest.raises(BuildError, match=r"\$8003"):
        _check_changes(source, bytes(patched), (Area("T", 0x8040, 8, "free"),))


def test_overflow_fails(tmp_path, source_rom_path):
    area = Area("T", 0x87CD, 2, "free")
    with pytest.raises(BuildError, match="overflow"):
        build(source_rom_path, _asm(tmp_path, '.segment "T"\n  lda $1234\n'), tmp_path / "out", areas=(area,))


def test_header_never_changes(tmp_path, source_rom_path):
    area = Area("T", 0x87CD, 4, "free")
    res = build(source_rom_path, _asm(tmp_path, '.segment "T"\n  nop\n'), tmp_path / "out", areas=(area,))
    assert res.rom.read_bytes()[:16] == source_rom_path.read_bytes()[:16]


def test_ines1_patch_applies_to_ines1_rom(tmp_path, source_rom_path):
    area = Area("T", 0x87CD, 4, "free")
    res = build(source_rom_path, _asm(tmp_path, '.segment "T"\n  nop\n'), tmp_path / "out", areas=(area,))
    ines1 = HEADERS["ines1"] + source_rom_path.read_bytes()[16:]
    out = bps.decode(ines1, res.patches["ines1"].read_bytes())
    assert out[:16] == HEADERS["ines1"]
    assert out[16:] == res.rom.read_bytes()[16:]


def test_wrong_toolchain_is_refused(tmp_path, source_rom_path, monkeypatch):
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "ca65").write_text("#!/bin/sh\necho 'ca65 V2.17 - Git deadbee'\n")
    (fake / "ca65").chmod(0o755)
    monkeypatch.setenv("PATH", f"{fake}{os.pathsep}{os.environ['PATH']}")
    with pytest.raises(BuildError, match="5552824"):
        build(source_rom_path, _asm(tmp_path, "; x\n"), tmp_path / "out", areas=())


def test_unused_area_takes_only_our_bytes(tmp_path, source_rom_path):
    """An 'unused' area (proven unused by the study, not $FF) keeps its original bytes past our code."""
    area = Area("U", 0xFF09, 8, "unused")
    res = build(source_rom_path, _asm(tmp_path, '.segment "U"\n  lda #$00\n'), tmp_path / "out", areas=(area,))
    source, out = source_rom_path.read_bytes(), res.rom.read_bytes()
    start = 16 + body_offset(0xFF09)
    assert out[start:start + 2] == b"\xA9\x00"
    assert out[start + 2:start + 8] == source[start + 2:start + 8]
    assert res.changed[0][0] == 0xFF09
