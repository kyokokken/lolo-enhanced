import hashlib

import pytest

from tools import bps
from tools.mesen import MesenError, boot_to_level_1_1, run, run_many
from tools.rom import body_offset

pytestmark = pytest.mark.mesen

READ_TILES = """
lolo.on_frame(1, function()
  for _, rc in ipairs({{6,12},{6,13},{7,12},{7,13},{12,24},{12,25},{13,24},{13,25}}) do
    lolo.out("t" .. rc[1] .. "," .. rc[2], lolo.tile(rc[1], rc[2]))
  end
  lolo.out("a6,12", lolo.attr(6, 12))
  lolo.out("a12,24", lolo.attr(12, 24))
  lolo.out("pw", lolo.tile(17, 28) .. "," .. lolo.tile(17, 29))
  for r = 18, 23 do lolo.out("box" .. r, lolo.tile(r, 28) .. "," .. lolo.tile(r, 29)) end
  lolo.out("shots", lolo.tile(10, 29))
  lolo.finish()
end)
"""


@pytest.fixture(scope="module")
def level_1_1(source_rom_path):
    return source_rom_path, boot_to_level_1_1(source_rom_path)


@pytest.fixture(scope="module")
def tiles(level_1_1):
    rom, state = level_1_1
    return run(rom, READ_TILES, frames=5, load_state=state).results


def test_boot_reaches_level_1_1(tiles):
    for r, c in [(6, 12), (12, 24)]:
        got = [int(tiles[f"t{r + dr},{c + dc}"]) for dr, dc in [(0, 0), (0, 1), (1, 0), (1, 1)]]
        assert got == [0x40, 0x50, 0x41, 0x51]


def test_hearts_use_palette_0_in_original(tiles):
    assert tiles["a6,12"] == "0"
    assert tiles["a12,24"] == "0"


def test_hud_layout(tiles):
    assert tiles["pw"] == f"{0x70},{0x71}"
    for r in (18, 20, 22):
        assert tiles[f"box{r}"] == f"{0xA2},{0xB2}"
        assert tiles[f"box{r + 1}"] == f"{0xA3},{0xB3}"
    assert tiles["shots"] == str(0xE0)


def test_mesen_applies_our_bps(tmp_path, source_rom_path):
    source = source_rom_path.read_bytes()
    target = bytearray(source)
    target[16 + body_offset(0x87CD)] = 0xEA
    patch = tmp_path / "t.bps"
    patch.write_bytes(bps.encode(source, bytes(target)))
    script = """
lolo.on_frame(1, function()
  lolo.out("b", emu.read(0x07CD, emu.memType.nesPrgRom))
  lolo.finish()
end)
"""
    result = run(source_rom_path, script, frames=3, patch=patch)
    assert result.results["b"] == str(0xEA)
    loaded = next(e for e in result.events if e.get("event") == "loaded")
    assert loaded["sha1"].lower() in {
        hashlib.sha1(bytes(target)).hexdigest(),
        hashlib.sha1(source).hexdigest(),
    }


def test_lua_errors_are_reported(source_rom_path):
    with pytest.raises(MesenError, match="nil value"):
        run(source_rom_path, "lolo.on_frame(1, function() local x = nil; x.y = 1 end)", frames=3)


def test_run_many_keeps_order(source_rom_path):
    jobs = [dict(rom=source_rom_path, script=f'lolo.on_frame(1, function() lolo.out("n", {n}); lolo.finish() end)', frames=3)
            for n in range(4)]
    assert [r.results["n"] for r in run_many(jobs)] == ["0", "1", "2", "3"]
