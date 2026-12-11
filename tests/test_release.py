"""What the public repository ships: the two patches, the README, and never the ROM."""

import hashlib
import re
import subprocess
import zlib

import pytest

from tools.build import PATCH_NAMES, build
from tools.mesen import run
from tools.symbols import ROOT

PATCHES = ROOT / "patches"
README = ROOT / "README.md"


@pytest.fixture(scope="module")
def clean_build(source_rom_path):
    return build(source_rom_path, out_dir=ROOT / "research" / "local" / "release-build")


def test_patches_are_current(clean_build):
    for kind, name in PATCH_NAMES.items():
        assert (PATCHES / name).read_bytes() == clean_build.patches[kind].read_bytes(), name


@pytest.mark.mesen
def test_mesen_loads_release_patch(clean_build, source_rom_path):
    script = """
lolo.on_frame(1, function()
  local t = {}
  for a = 0, 0x7FFF do t[#t + 1] = string.format("%02x", emu.read(a, emu.memType.nesPrgRom)) end
  lolo.out("prg", table.concat(t)); lolo.finish()
end)
"""
    res = run(source_rom_path, script, frames=3, patch=PATCHES / PATCH_NAMES["nes2"])
    built = clean_build.rom.read_bytes()
    assert bytes.fromhex(res.results["prg"]) == built[16:16 + 0x8000]


def test_readme_hashes(clean_build):
    text = README.read_text()
    result_sha1 = hashlib.sha1(clean_build.rom.read_bytes()).hexdigest().upper()
    for value in ("71BF075F", "ADFE24B8CFB6411DDEA238058D027EC0458FA3C4", "3D59CDDD", "D9C4CBF7", result_sha1):
        assert value in text.upper(), value


def test_readme_result_crc(clean_build):
    crc = f"{zlib.crc32(clean_build.rom.read_bytes()):08X}"
    assert crc in README.read_text().upper()


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [ROOT / p for p in out.decode().split("\0") if p]


def test_repo_has_no_rom(source_rom_path):
    files = tracked_files()
    assert files
    for path in files:
        assert path.suffix.lower() not in {".nes", ".mss", ".cdl", ".zip"}, path
        assert path.stat().st_size <= 1_000_000, path
    rom = source_rom_path.read_bytes()
    windows = {rom[i:i + 64] for i in range(0, len(rom) - 63) if len(set(rom[i:i + 64])) > 1}
    for path in files:
        if path.parent == PATCHES:
            continue
        data = path.read_bytes()
        hit = next((i for i in range(len(data) - 63) if data[i:i + 64] in windows), None)
        assert hit is None, f"{path} holds 64 bytes of the ROM at {hit}"


def test_readme_claims_only_what_was_tested():
    """Claims the final review found false or too broad stay out; their honest versions stay in."""
    text = README.read_text()
    for false in ("pause", "never run or read", "about an hour"):
        assert false not in text, false
    for honest in ("frame counter", "ending", "not included", "screen is off"):
        assert honest in text, honest


def test_readme_demo_is_an_animated_webp():
    """GitHub never autoplays README videos; an animated WebP plays and loops by itself."""
    images = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", README.read_text())
    assert images == ["docs/images/demo.webp"]
    data = (ROOT / images[0]).read_bytes()
    assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    assert b"ANIM" in data[:64] and data.count(b"ANMF") > 100
    assert len(data) <= 1_000_000
