"""The ROM built from our assembly, for game tests that compare it with the original."""

from pathlib import Path

import pytest

from tools.build import build
from tools.symbols import ROOT

BUILD_DIR = ROOT / "research" / "local" / "test-build"


@pytest.fixture(scope="session")
def patched_rom(source_rom_path) -> tuple[Path, Path]:
    """(built ROM, its NES 2.0 BPS patch), built once per test session."""
    res = build(source_rom_path, out_dir=BUILD_DIR)
    return res.rom, res.patches["nes2"]


def parse_attrs(text: str) -> dict[tuple[int, int], int]:
    """lolo.play_attrs() output -> {(row, col): palette}."""
    out = {}
    for item in text.split():
        where, pal = item.split("=")
        row, col = where.split(":")
        out[(int(row), int(col))] = int(pal)
    return out
