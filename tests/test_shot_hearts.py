"""Hearts that give shots are drawn with palette 2, on the built ROM."""

import json

import pytest

from tests.patched import parse_attrs
from tools.mesen import boot_to_level_1_1, boot_to_room_entry, run, run_many
from tools.oracle import REFERENCE

pytestmark = pytest.mark.mesen
READY = 700
LEVELS = json.loads(REFERENCE.read_text())["levels"]
SHOT_PAL, PLAIN_PAL, FLOOR_PAL = 2, 0, 1
SLOW = 16  # frames of each colour of a flashing heart with shots


def heart_tiles(row, col):
    return f'string.format("%02x %02x %02x %02x", lolo.tile({row}, {col}), lolo.tile({row}, {col + 1}), ' \
           f'lolo.tile({row + 1}, {col}), lolo.tile({row + 1}, {col + 1}))'


def at_ready(level):
    return f"""
lolo.warp({level})
lolo.on_frame(lolo.READY, function() lolo.out("attrs", lolo.play_attrs()); lolo.finish() end)
"""


@pytest.fixture(scope="module")
def roms(patched_rom, source_rom_path):
    return {"patched": patched_rom[0], "original": source_rom_path}


@pytest.fixture(scope="module")
def entries(roms):
    return {k: boot_to_room_entry(rom) for k, rom in roms.items()}


def both(roms, entries, script, frames):
    """Run the same script on the patched ROM and on the original, in parallel."""
    jobs = [dict(rom=roms[k], script=script, frames=frames, load_state=entries[k]) for k in ("patched", "original")]
    patched, original = run_many(jobs)
    return patched.results, original.results


def test_1_1_shot_hearts_palette_2(roms, entries):
    script = f"""
lolo.warp(0)
lolo.on_frame(lolo.READY, function()
  lolo.out("shot", lolo.attr(12, 24)); lolo.out("plain", lolo.attr(6, 12))
  lolo.out("shot_tiles", {heart_tiles(12, 24)}); lolo.out("plain_tiles", {heart_tiles(6, 12)})
  lolo.finish()
end)
"""
    patched, original = both(roms, entries, script, READY + 5)
    assert (patched["shot"], patched["plain"]) == (str(SHOT_PAL), str(PLAIN_PAL))
    assert patched["shot_tiles"] == patched["plain_tiles"] == original["shot_tiles"] == "40 50 41 51"


@pytest.mark.slow
def test_all_levels_shot_hearts(roms, entries):
    jobs = [dict(rom=roms[k], script=at_ready(lv["index"]), frames=READY + 5, load_state=entries[k])
            for lv in LEVELS for k in ("patched", "original")]
    results = run_many(jobs)
    for i, lv in enumerate(LEVELS):
        patched = parse_attrs(results[2 * i].results["attrs"])
        original = parse_attrs(results[2 * i + 1].results["attrs"])
        hearts = {(h["row"], h["col"]): h["shots"] for h in lv["hearts"]}
        for where, pal in patched.items():
            if where in hearts:
                assert pal == (SHOT_PAL if hearts[where] else PLAIN_PAL), (lv["name"], where)
            else:
                assert pal == original[where], (lv["name"], where)


def test_floor_unchanged_after_pickup(roms, entries):
    script = f"""
lolo.warp(0)
lolo.on_frame(lolo.READY, function() lolo.collect_heart(12, 24) end)
lolo.on_frame(lolo.READY + 30, function()
  lolo.out("attr", lolo.attr(12, 24)); lolo.out("tiles", {heart_tiles(12, 24)}); lolo.finish()
end)
"""
    patched, original = both(roms, entries, script, READY + 35)
    assert patched == original
    assert patched["attr"] == str(FLOOR_PAL)


def runs(seq):
    """[(value, how many frames in a row)] of a sequence."""
    out = []
    for v in seq:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return [tuple(r) for r in out]


def test_shot_hearts_flash_slowly(roms, entries):
    """When one heart is left, the hearts that give shots flash at their own pace, slower than
    the others, so they still stand out: SLOW frames orange (palette 2),
    SLOW frames in the flash colour (palette 1). The plain hearts flash as in the original,
    and when the power arrives the hearts with shots are orange again: the last heart is
    taken while they show the flash colour, so they have to change back."""
    room = next(lv for lv in LEVELS if lv["index"] == 9)
    assert room["powers"] == [{"kind": "arrow", "after": 3}]
    plain = [h for h in room["hearts"] if not h["shots"]]
    shot = [h for h in room["hearts"] if h["shots"]]
    assert len(plain) >= 3 and shot
    watch = plain[3:] + shot  # hearts still on the board during and after the flash
    probe = " .. ".join(f'lolo.attr({h["row"]}, {h["col"]})' for h in watch)
    last = 40 + 5 * 2 * SLOW
    script = f"""
lolo.warp(9)
lolo.on_frame(lolo.READY, function() lolo.collect_heart({plain[0]["row"]}, {plain[0]["col"]}) end)
lolo.on_frame(lolo.READY + 30, function() lolo.collect_heart({plain[1]["row"]}, {plain[1]["col"]}) end)
local seen = {{}}
for f = lolo.READY + 40, lolo.READY + {last} do
  lolo.on_frame(f, function() seen[#seen + 1] = {probe} end)
end
lolo.on_frame(lolo.READY + {last + 1}, function() lolo.out("flash", table.concat(seen, " ")) end)
local taken = false
for f = lolo.READY + {last + 10}, lolo.READY + {last + 10 + 2 * SLOW} do
  lolo.on_frame(f, function()
    if not taken and lolo.attr({shot[0]["row"]}, {shot[0]["col"]}) == {FLOOR_PAL} then
      taken = true
      lolo.out("at_pickup", {probe})
      lolo.collect_heart({plain[2]["row"]}, {plain[2]["col"]})
    end
  end)
end
lolo.on_frame(lolo.READY + {last + 50 + 2 * SLOW}, function() lolo.out("after", {probe}); lolo.finish() end)
"""
    patched, original = both(roms, entries, script, READY + last + 55 + 2 * SLOW)
    n_plain = len(plain) - 3
    flash_p, flash_o = patched["flash"].split(), original["flash"].split()
    assert [s[:n_plain] for s in flash_p] == [s[:n_plain] for s in flash_o]  # plain hearts flash as before
    for k in range(len(shot)):
        original_shot = [s[n_plain + k] for s in flash_o]
        assert set(original_shot) == {"0", "1"}  # the window is inside the flash
        patched_shot = runs(s[n_plain + k] for s in flash_p)
        assert {v for v, _ in patched_shot} == {"1", "2"}, patched_shot
        assert len(patched_shot) >= 5 and all(n == SLOW for _, n in patched_shot[1:-1]), patched_shot
    assert patched["at_pickup"][n_plain] == str(FLOOR_PAL)
    assert patched["after"] == str(PLAIN_PAL) * n_plain + str(SHOT_PAL) * len(shot)


def test_after_death_same_as_start(roms, entries):
    script = """
lolo.warp(0)
lolo.on_frame(lolo.READY, function() lolo.out("start", lolo.play_attrs()); lolo.collect_heart(12, 24) end)
lolo.on_frame(lolo.READY + 20, function() lolo.die() end)
lolo.on_frame(lolo.READY + 600, function()
  lolo.out("again", lolo.play_attrs()); lolo.out("lives", lolo.ram(SYM.RAM_LIVES)); lolo.finish()
end)
"""
    patched, _ = both(roms, entries, script, READY + 605)
    assert patched["lives"] == "4"
    assert parse_attrs(patched["again"]) == parse_attrs(patched["start"])
    assert parse_attrs(patched["start"])[(12, 24)] == SHOT_PAL


def test_natural_entry(patched_rom):
    rom = patched_rom[0]
    script = """
lolo.on_frame(5, function() lolo.out("shot", lolo.attr(12, 24)); lolo.out("plain", lolo.attr(6, 12)); lolo.finish() end)
"""
    res = run(rom, script, 10, load_state=boot_to_level_1_1(rom)).results
    assert (res["shot"], res["plain"]) == (str(SHOT_PAL), str(PLAIN_PAL))
