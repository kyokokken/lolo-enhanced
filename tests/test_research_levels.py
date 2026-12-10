"""Proofs, on the original ROM in Mesen, of the symbols in asm/original.inc."""

import pytest

from tools.mesen import boot_to_level_1_1, boot_to_room_entry, run
from tools.symbols import load_symbols

pytestmark = pytest.mark.mesen
SYM = load_symbols()

DUMP_NAMETABLE = """
local function nametable()
  local t = {}
  for a = 0x2000, 0x23FF do t[#t + 1] = string.format("%02x", emu.read(a, emu.memType.nesPpuMemory)) end
  return table.concat(t)
end
"""


@pytest.fixture(scope="module")
def entry(source_rom_path):
    return source_rom_path, boot_to_room_entry(source_rom_path)


def _warp_nametable(entry, level):
    rom, state = entry
    script = DUMP_NAMETABLE + f"""
lolo.warp({level})
lolo.on_frame(lolo.READY, function() lolo.out("nt", nametable()); lolo.out("level", lolo.ram(SYM.RAM_LEVEL)); lolo.finish() end)
"""
    res = run(rom, script, frames=lolo_ready() + 5, load_state=state).results
    assert int(res["level"]) == level
    return res["nt"]


def lolo_ready():
    return 700


def test_warp_level_0_matches_natural_1_1(entry, source_rom_path):
    natural = run(source_rom_path, DUMP_NAMETABLE + """
lolo.on_frame(1, function() lolo.out("nt", nametable()); lolo.finish() end)
""", frames=5, load_state=boot_to_level_1_1(source_rom_path)).results["nt"]
    assert _warp_nametable(entry, 0) == natural


def test_warp_distinct_levels(entry):
    tables = {lv: _warp_nametable(entry, lv) for lv in (0, 5, 30)}
    assert len(set(tables.values())) == 3


@pytest.mark.slow
def test_warp_every_level_is_distinct(entry):
    tables = [_warp_nametable(entry, lv) for lv in range(SYM["LEVEL_COUNT"])]
    assert len(set(tables)) == SYM["LEVEL_COUNT"]


COLLECT_ALL = """
lolo.warp(LEVEL)
local hearts = {}
local step = 0
lolo.on_frame(lolo.READY, function()
  hearts = lolo.hearts()
  lolo.out("count", #hearts)
  lolo.out("total", lolo.ram(SYM.RAM_HEARTS_TOTAL))
  lolo.out("slots", lolo.ram(SYM.RAM_POWER_KIND) .. "," .. lolo.ram(SYM.RAM_POWER_AT))
end)
for i = 1, 12 do
  lolo.on_frame(lolo.READY + i * 30, function()
    local h = hearts[i]
    if h then
      local shots = lolo.ram(SYM.RAM_SHOTS)
      lolo.collect_heart(h.row, h.col)
      lolo.on_frame(lolo.frame() + 10, function()
        lolo.out("h" .. i, string.format("%d,%d,%02x,%d,%d", h.row, h.col, h.kind,
          lolo.ram(SYM.RAM_SHOTS) - shots, lolo.ram(SYM.RAM_HEARTS_TAKEN)))
        local seen = {}
        for f = 0, 7 do
          lolo.on_frame(lolo.frame() + f, function() seen[#seen + 1] = lolo.attr(18, 28) end)
        end
        lolo.on_frame(lolo.frame() + 9, function()
          local cycling = 0
          for k = 2, #seen do if seen[k] ~= seen[1] then cycling = 1 end end
          lolo.out("cyc" .. i, cycling)
        end)
      end)
    end
  end)
end
lolo.on_frame(lolo.READY + 13 * 30, function() lolo.finish() end)
"""


def _collect_all(entry, level):
    rom, state = entry
    script = COLLECT_ALL.replace("LEVEL", str(level))
    return run(rom, script, frames=700 + 13 * 30 + 10, load_state=state).results


def test_heart_counter_and_shot_flag(entry):
    res = _collect_all(entry, 0)
    assert res["count"] == "2" and res["total"] == "2"
    rows = [res[f"h{i}"].split(",") for i in (1, 2)]
    for row, col, kind, shots, taken in rows:
        assert shots == ("2" if kind == "4d" else "0")
    assert [r[4] for r in rows] == ["1", "2"]
    assert {(r[0], r[1], r[2]) for r in rows} == {("6", "12", "4c"), ("12", "24", "4d")}


def test_power_data_predicts_power(entry):
    res = _collect_all(entry, 9)  # room 9: one arrow, available after 3 hearts
    assert res["slots"] == "1,3"
    assert [res[f"cyc{i}"] for i in (1, 2, 3)] == ["0", "0", "1"]


def test_die_restarts_room(entry):
    rom, state = entry
    script = """
lolo.warp(0)
lolo.on_frame(lolo.READY, function() lolo.collect_heart(6, 12) end)
lolo.on_frame(lolo.READY + 20, function()
  lolo.out("before", lolo.ram(SYM.RAM_HEARTS_TAKEN) .. "," .. lolo.ram(SYM.RAM_LIVES))
  lolo.die()
end)
lolo.on_frame(lolo.READY + 600, function()
  lolo.out("after", lolo.ram(SYM.RAM_HEARTS_TAKEN) .. "," .. lolo.ram(SYM.RAM_LIVES) .. "," .. lolo.tile(6, 12))
  lolo.finish()
end)
"""
    res = run(rom, script, frames=700 + 610, load_state=state).results
    assert res["before"] == "1,5"
    assert res["after"] == f"0,4,{0x40}"
