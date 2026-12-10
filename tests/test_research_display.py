"""Proofs, on the original ROM in Mesen, of the panel, video queue, flash and palettes."""

import pytest

from tools.mesen import boot_to_level_1_1, boot_to_room_entry, run, run_many
from tools.symbols import load_symbols

pytestmark = pytest.mark.mesen
SYM = load_symbols()
READY = 700
LEVEL_PALETTE = "0f200715 0f360719 0f370717"


@pytest.fixture(scope="module")
def entry(source_rom_path):
    return source_rom_path, boot_to_room_entry(source_rom_path)


def test_queue_write_appears(source_rom_path):
    script = """
lolo.on_frame(10, function()
  local i = lolo.ram(SYM.RAM_QUEUE_WRITE)
  for k, b in ipairs({0x23, 0x80, 1, 0xE7}) do
    emu.write(SYM.PPU_QUEUE + ((i + k - 1) & 0xFF), b, emu.memType.nesInternalRam)
  end
  emu.write(SYM.RAM_QUEUE_WRITE, (i + 4) & 0xFF, emu.memType.nesInternalRam)
  lolo.out("before", lolo.tile(28, 0))
end)
lolo.on_frame(12, function() lolo.out("after", lolo.tile(28, 0)); lolo.finish() end)
"""
    res = run(source_rom_path, script, frames=15, load_state=boot_to_level_1_1(source_rom_path)).results
    assert res["before"] == str(0xFF)
    assert res["after"] == str(0xE7)


BOX = """
lolo.warp(LEVEL)
lolo.on_frame(lolo.READY, function()
  lolo.out("tiles", string.format("%02x %02x %02x %02x", lolo.tile(18, 28), lolo.tile(18, 29), lolo.tile(19, 28), lolo.tile(19, 29)))
  lolo.out("attr", lolo.attr(18, 28))
  lolo.finish()
end)
"""


def test_power_icon_tiles(entry):
    rom, state = entry
    jobs = [dict(rom=rom, script=BOX.replace("LEVEL", str(lv)), frames=READY + 5, load_state=state)
            for lv in (9, 10, 8)]
    arrow, bridge, hammer = (r.results for r in run_many(jobs))
    assert arrow == {"tiles": "2c 3c 2d 3d", "attr": "1", "done": "1"}
    assert bridge == {"tiles": "4b 5b 4b 5b", "attr": "1", "done": "1"}
    assert hammer == {"tiles": "c6 d6 c7 d7", "attr": "2", "done": "1"}


FLASH = """
lolo.warp(9)
local hearts
local function attrs()
  local t = {}
  for _, h in ipairs(lolo.hearts()) do t[#t + 1] = string.format("%02x:%d", h.kind, lolo.attr(h.row, h.col)) end
  return table.concat(t, " ")
end
local function others()
  local t = {}
  for r = 4, 25, 2 do for c = 4, 25, 2 do
    local k = lolo.ram(SYM.RAM_MAP + (r // 2) * 16 + (c // 2))
    if k ~= SYM.CELL_HEART and k ~= SYM.CELL_HEART_SHOTS then t[#t + 1] = lolo.attr(r, c) end
  end end
  return table.concat(t)
end
local function palette()
  local t = {}
  for a = 0, 31 do  -- palette 3 ($0C-$0F) is the water animation, left out
    if a < 12 or a > 15 then t[#t + 1] = string.format("%02x", emu.read(a, emu.memType.nesPaletteRam)) end
  end
  return table.concat(t)
end
lolo.on_frame(lolo.READY, function() hearts = lolo.hearts(); lolo.out("pal0", palette()); lolo.out("oth0", others()) end)
lolo.on_frame(lolo.READY + 10, function() lolo.collect_heart(hearts[1].row, hearts[1].col) end)
lolo.on_frame(lolo.READY + 40, function() lolo.collect_heart(hearts[2].row, hearts[2].col) end)
for f = 0, 7 do
  lolo.on_frame(lolo.READY + 60 + f, function()
    lolo.out("flash" .. f, attrs()); lolo.out("pal" .. (f + 1), palette()); lolo.out("oth" .. (f + 1), others())
  end)
end
lolo.on_frame(lolo.READY + 80, function() lolo.collect_heart(hearts[3].row, hearts[3].col) end)
lolo.on_frame(lolo.READY + 100, function() lolo.out("end", attrs()); lolo.finish() end)
"""


def test_flash_mechanism(entry):
    rom, state = entry
    res = run(rom, FLASH, frames=READY + 105, load_state=state).results
    # colours and the other cells never change: the flash is in the attributes of the hearts only
    assert len({res[f"pal{f}"] for f in range(9)}) == 1
    assert len({res[f"oth{f}"] for f in range(1, 9)}) == 1  # oth0 still has the two hearts taken later
    frames = [res[f"flash{f}"].split() for f in range(8)]
    values = {cell.split(":")[1] for frame in frames for cell in frame}
    assert values == {"0", "1"}
    # once the power arrives, every heart left (with or without shots) is back in palette 0
    assert all(cell.endswith(":0") for cell in res["end"].split())


PALETTE = """
lolo.warp(LEVEL)
lolo.on_frame(lolo.READY, function()
  local t = {}
  for p = 0, 2 do
    local s = ""
    for i = 0, 3 do s = s .. string.format("%02x", emu.read(p * 4 + i, emu.memType.nesPaletteRam)) end
    t[#t + 1] = s
  end
  lolo.out("bg", table.concat(t, " "))
  lolo.finish()
end)
"""


def _palettes(entry, levels):
    rom, state = entry
    jobs = [dict(rom=rom, script=PALETTE.replace("LEVEL", str(lv)), frames=READY + 5, load_state=state)
            for lv in levels]
    return [r.results["bg"] for r in run_many(jobs)]


def test_palettes_0_to_2_fixed(entry):
    assert _palettes(entry, [0, 23, 30]) == [LEVEL_PALETTE] * 3


@pytest.mark.slow
def test_palettes_0_to_2_fixed_in_every_room(entry):
    assert _palettes(entry, range(SYM["LEVEL_COUNT"])) == [LEVEL_PALETTE] * SYM["LEVEL_COUNT"]


TRACK = """
lolo.warp(9)
local xs = {}
for f = lolo.READY, lolo.READY + 60, 5 do
  lolo.on_frame(f, function() xs[#xs + 1] = lolo.ram(SYM.RAM_LOLO_X) .. "," .. lolo.ram(SYM.RAM_LOLO_Y) end)
end
lolo.on_frame(lolo.READY + 61, function() lolo.out("track", table.concat(xs, " ")); lolo.out("lives", lolo.ram(SYM.RAM_LIVES)) end)
lolo.on_frame(lolo.READY + 600, function() lolo.out("lives_later", lolo.ram(SYM.RAM_LIVES)); lolo.finish() end)
"""


def _tracks(entry, extra_inputs):
    """Lolo walks (right, then down) with and without extra_inputs pressed at READY+10."""
    rom, state = entry
    walk = [f"0:right@{READY}-{READY + 30}", f"0:down@{READY + 31}-{READY + 60}"]
    plain, other = run_many([dict(rom=rom, script=TRACK, frames=READY + 605, load_state=state, inputs=walk + extra)
                             for extra in ([], extra_inputs)])
    return plain.results, other.results


def test_start_does_not_pause(entry):
    """There is no pause in play: START changes nothing (the original only reads it on menus)."""
    plain, start = _tracks(entry, [f"0:start@{READY + 10}-{READY + 14}"])
    assert len(set(plain["track"].split())) > 3  # Lolo really walks
    assert start["track"] == plain["track"]
    assert start["lives_later"] == plain["lives_later"] == "5"


def test_select_gives_up(entry):
    """SELECT in play is the give-up button: Lolo dies and the room starts again."""
    plain, select = _tracks(entry, [f"0:select@{READY + 10}-{READY + 14}"])
    assert plain["lives_later"] == "5"
    assert select["lives_later"] == "4"
