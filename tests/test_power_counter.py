"""Next to each power box, the number of hearts it still needs, on the built ROM."""

import json

import pytest

from tools.mesen import boot_to_level_1_1, boot_to_room_entry, run, run_many
from tools.oracle import ICON_KIND, REFERENCE

pytestmark = pytest.mark.mesen
READY = 700
STEP = 40
LEVELS = json.loads(REFERENCE.read_text())["levels"]
POWER_ROOMS = [lv for lv in LEVELS if lv["powers"]]
PLAIN_ROOMS = [lv for lv in LEVELS if not lv["powers"]]
DIGIT0, BLANK = 0xE0, 0xFF
PANEL_ROWS = range(16, 26)

# Lua: the panel right of the play area, rows 16-25: tiles of columns 28-31 and the
# palettes of the box column (28) and of the digit column (30).
PANEL = """
local function panel()
  local t = {}
  for r = 16, 25 do
    t[#t + 1] = string.format("%02x%02x%02x%02x", lolo.tile(r, 28), lolo.tile(r, 29), lolo.tile(r, 30), lolo.tile(r, 31))
  end
  for r = 16, 24, 2 do t[#t + 1] = lolo.attr(r, 28) .. lolo.attr(r, 30) end
  return table.concat(t, " ")
end
"""


def parse_panel(text):
    """panel() -> ({(row, col): tile}, {(row, col): palette})."""
    items = text.split()
    tiles = {(r, 28 + i): int(items[r - 16][2 * i:2 * i + 2], 16) for r in PANEL_ROWS for i in range(4)}
    attrs = {}
    for k, r in enumerate(range(16, 25, 2)):
        attrs[(r, 28)], attrs[(r, 30)] = int(items[10 + k][0]), int(items[10 + k][1])
    return tiles, attrs


def boxes(tiles):
    """Box index (0-2) of each power, in box order, from the icons in column 28."""
    return [b for b in range(3) if tiles[(18 + 2 * b, 28)] in ICON_KIND]


def digit(n):
    return DIGIT0 + n if n > 0 else BLANK


def session(level):
    """Take every heart, one each STEP frames; panel after each heart and every 4 frames."""
    return PANEL + f"""
lolo.warp({level})
local hearts = {{}}
lolo.on_frame(lolo.READY, function() hearts = lolo.hearts(); lolo.out("start", panel()) end)
for i = 1, 16 do
  lolo.on_frame(lolo.READY + i * {STEP}, function()
    local h = hearts[i]
    if h then lolo.collect_heart(h.row, h.col) end
  end)
  lolo.on_frame(lolo.READY + i * {STEP} + 30, function()
    if hearts[i] then lolo.out("h" .. i, lolo.ram(SYM.RAM_HEARTS_TAKEN) .. "|" .. panel()) end
  end)
end
for f = lolo.READY, lolo.READY + 17 * {STEP}, 4 do
  lolo.on_frame(f, function() lolo.out("f" .. f, panel()) end)
end
lolo.on_frame(lolo.READY + 17 * {STEP} + 1, function() lolo.finish() end)
"""


@pytest.fixture(scope="module")
def roms(patched_rom, source_rom_path):
    return {"patched": patched_rom[0], "original": source_rom_path}


@pytest.fixture(scope="module")
def entries(roms):
    return {k: boot_to_room_entry(rom) for k, rom in roms.items()}


def sessions(roms, entries, levels):
    """{level index: (patched results, original results)} for the session above."""
    jobs = [dict(rom=roms[k], script=session(lv["index"]), frames=READY + 17 * STEP + 5, load_state=entries[k])
            for lv in levels for k in ("patched", "original")]
    res = run_many(jobs)
    return {lv["index"]: (res[2 * i].results, res[2 * i + 1].results) for i, lv in enumerate(levels)}


@pytest.fixture(scope="module")
def power_sessions(roms, entries):
    return sessions(roms, entries, POWER_ROOMS)


def test_single_digit_always():
    assert POWER_ROOMS and all(p["after"] <= 9 for lv in POWER_ROOMS for p in lv["powers"])


def test_pending_power_shown(power_sessions):
    for lv in POWER_ROOMS:
        patched, original = (parse_panel(r["start"]) for r in power_sessions[lv["index"]])
        tiles, _ = patched
        where = boxes(original[0])
        assert len(where) == len(lv["powers"]), lv["name"]
        for b in range(3):
            power = lv["powers"][where.index(b)] if b in where else None
            assert tiles[(19 + 2 * b, 30)] == (digit(power["after"]) if power else BLANK), (lv["name"], b)
            assert tiles[(18 + 2 * b, 30)] == BLANK, (lv["name"], b)
        for r in PANEL_ROWS:
            for c in (28, 29):
                assert tiles[(r, c)] == original[0][(r, c)], (lv["name"], r, c)


def test_counts_down(power_sessions):
    for lv in POWER_ROOMS:
        patched, original = power_sessions[lv["index"]]
        where = boxes(parse_panel(original["start"])[0])
        for i in range(1, len(lv["hearts"]) + 1):
            taken, text = patched[f"h{i}"].split("|")
            tiles, _ = parse_panel(text)
            assert int(taken) == i, (lv["name"], i)
            for k, b in enumerate(where):
                assert tiles[(19 + 2 * b, 30)] == digit(lv["powers"][k]["after"] - i), (lv["name"], i, b)


def test_boxes_like_original(power_sessions):
    for lv in POWER_ROOMS:
        patched, original = power_sessions[lv["index"]]
        samples = [k for k in original if k.startswith("f")]
        assert len(samples) > 100
        for key in samples:
            pt, pa = parse_panel(patched[key])
            ot, oa = parse_panel(original[key])
            assert {w: t for w, t in pt.items() if w[1] in (28, 29)} == \
                   {w: t for w, t in ot.items() if w[1] in (28, 29)}, (lv["name"], key)
            for (r, c), pal in pa.items():
                if c == 30 and pt[(r + 1, 30)] == digit(1):
                    assert pal in (oa[(r, c)], 1), (lv["name"], key, r)  # test_digit_1_flashes_with_the_hearts
                else:
                    assert pal == oa[(r, c)], (lv["name"], key, r, c)


@pytest.mark.slow
def test_no_power_levels_untouched(roms, entries):
    for index, (patched, original) in sessions(roms, entries, PLAIN_ROOMS).items():
        for key in original:
            if key.startswith(("f", "h", "start")):
                assert patched[key] == original[key], (index, key)


def flash_session(level, take, watch, delays):
    """Take the hearts `take`, the i-th (from 1) at READY + i * STEP + delays.get(i, 0); every
    frame, the three digits, their palettes, the palette of the heart `watch` and RAM_FLASH."""
    end = READY + (len(take) + 1) * STEP
    cells = ", ".join(f'{{{h["row"]}, {h["col"]}, {delays.get(i, 0)}}}' for i, h in enumerate(take, 1))
    return f"""
lolo.warp({level})
local take = {{{cells}}}
for i, h in ipairs(take) do
  lolo.on_frame(lolo.READY + i * {STEP} + h[3], function() lolo.collect_heart(h[1], h[2]) end)
end
for f = lolo.READY, {end} do
  lolo.on_frame(f, function()
    lolo.out("f" .. f, string.format("%02x%02x%02x %d%d%d %d %02x",
      lolo.tile(19, 30), lolo.tile(21, 30), lolo.tile(23, 30), lolo.attr(19, 30), lolo.attr(21, 30),
      lolo.attr(23, 30), lolo.attr({watch["row"]}, {watch["col"]}), lolo.ram(SYM.RAM_FLASH)))
  end)
end
lolo.on_frame({end + 1}, function() lolo.finish() end)
"""


@pytest.mark.parametrize("level", [23, 33])
def test_digit_1_flashes_with_the_hearts(roms, entries, level):
    """One heart left for a power: its digit 1 flashes with the hearts, frame by frame like a
    heart in an odd cell (the digit's cell is in map column 15, an odd cell), palette 0 / 1.
    The other digits keep the palette of the original, and the cell of the 1 gets it back
    when the power arrives. Room 23 (5-4): bridges after 3 and 5, so a 1 flashes next to a 3.
    Room 33 (7-4): arrows after 3 and 4, so one flash runs straight into the next.
    The flash palette changes every 2 frames: the second power's heart is taken 2 frames
    later in the cycle, so one power arrives on each palette of the 1."""
    room = next(lv for lv in POWER_ROOMS if lv["index"] == level)
    plain = [h for h in room["hearts"] if not h["shots"]]
    watch = next(h for h in plain if (h["col"] // 2) % 2 == 1)  # a plain heart in an odd cell
    take = [h for h in plain if h is not watch][:max(p["after"] for p in room["powers"])]
    assert len(take) == max(p["after"] for p in room["powers"])
    delays = {p["after"]: 2 * k for k, p in enumerate(sorted(room["powers"], key=lambda p: p["after"]))}
    script = flash_session(level, take, watch, delays)
    frames = READY + (len(take) + 1) * STEP + 5
    patched, original = (r.results for r in run_many(
        [dict(rom=roms[k], script=script, frames=frames, load_state=entries[k]) for k in ("patched", "original")]))
    keys = sorted((k for k in patched if k.startswith("f")), key=lambda k: int(k[1:]))
    rows = [patched[k].split() for k in keys]
    assert all(original[k].split()[1] == "000" for k in keys)  # in the original the digits keep palette 0
    flashed = {b: [] for b in range(3)}  # palettes of each 1 while the hearts flash
    arrived = {}  # palette of each 1 in its last frame, when its power arrived
    for prev, (tiles, pals, heart, flash) in zip(rows, rows[1:]):
        for b in range(3):
            tile, before = tiles[2 * b:2 * b + 2], prev[0][2 * b:2 * b + 2]
            if tile != before:
                if (before, tile) == ("e1", "ff"):
                    assert b not in arrived, b
                    arrived[b] = prev[1][b]
                continue  # the digit changes this frame: its palette may follow one frame later
            if tile == "e1":
                if int(flash, 16) < 0x80:
                    continue  # the power has just arrived: the blank digit is still in the video queue
                assert pals[b] == heart, (b, tiles, pals, heart)
                flashed[b].append(pals[b])
            else:
                assert pals[b] == "0", (b, tiles, pals)
    assert sorted(arrived) == [b for b in range(3) if flashed[b]] and len(arrived) == len(room["powers"])
    for b in arrived:
        assert len(flashed[b]) > STEP // 2 and set(flashed[b]) == {"0", "1"}, (b, flashed[b])
    # one power arrives on each palette of its 1, so the blank digits above had both to undo
    assert set(arrived.values()) == {"0", "1"}, arrived


def test_shot_counter_and_power_counter_coexist(roms, entries):
    room = next(lv for lv in POWER_ROOMS if lv["index"] == 8)
    shot = next(h for h in room["hearts"] if h["shots"])
    after = room["powers"][0]["after"]
    assert after - 1 != 2  # the two digits differ, so neither can pass for the other
    script = PANEL + f"""
lolo.warp(8)
lolo.on_frame(lolo.READY, function() lolo.collect_heart({shot["row"]}, {shot["col"]}) end)
lolo.on_frame(lolo.READY + 30, function()
  lolo.out("shots", lolo.tile(10, 29)); lolo.out("panel", panel()); lolo.finish()
end)
"""
    res = run(roms["patched"], script, READY + 35, load_state=entries["patched"]).results
    assert int(res["shots"]) == DIGIT0 + 2
    assert parse_panel(res["panel"])[0][(19, 30)] == digit(after - 1)


def test_select_give_up_resets_counter(roms, entries):
    """SELECT (give up) after two hearts: the room starts again with the counter of the room start."""
    room = next(lv for lv in POWER_ROOMS if lv["index"] == 23)
    h1, h2 = room["hearts"][:2]
    script = PANEL + f"""
lolo.warp(23)
lolo.on_frame(lolo.READY, function() lolo.out("start", panel()); lolo.collect_heart({h1["row"]}, {h1["col"]}) end)
lolo.on_frame(lolo.READY + 30, function() lolo.collect_heart({h2["row"]}, {h2["col"]}) end)
lolo.on_frame(lolo.READY + 60, function() lolo.out("two", panel()) end)
lolo.on_frame(lolo.READY + 650, function()
  lolo.out("again", panel()); lolo.out("lives", lolo.ram(SYM.RAM_LIVES)); lolo.finish()
end)
"""
    inputs = [f"0:select@{READY + 65}-{READY + 69}"]
    res = run(roms["patched"], script, READY + 655, load_state=entries["patched"], inputs=inputs).results
    assert res["lives"] == "4"
    assert parse_panel(res["two"])[0][(19, 30)] == digit(1)
    assert res["again"] == res["start"]


def test_after_death_counter_resets(roms, entries):
    room = next(lv for lv in POWER_ROOMS if lv["index"] == 23)
    h1, h2 = room["hearts"][:2]
    script = PANEL + f"""
lolo.warp(23)
lolo.on_frame(lolo.READY, function() lolo.out("start", panel()); lolo.collect_heart({h1["row"]}, {h1["col"]}) end)
lolo.on_frame(lolo.READY + 30, function() lolo.collect_heart({h2["row"]}, {h2["col"]}) end)
lolo.on_frame(lolo.READY + 60, function() lolo.out("two", panel()); lolo.die() end)
lolo.on_frame(lolo.READY + 650, function()
  lolo.out("again", panel()); lolo.out("lives", lolo.ram(SYM.RAM_LIVES)); lolo.finish()
end)
"""
    res = run(roms["patched"], script, READY + 655, load_state=entries["patched"]).results
    assert res["lives"] == "4"
    assert parse_panel(res["two"])[0][(19, 30)] == digit(1)
    assert res["again"] == res["start"]
    assert parse_panel(res["start"])[0][(19, 30)] == digit(3)


def test_natural_entry(roms):
    script = PANEL + 'lolo.on_frame(5, function() lolo.out("panel", panel()); lolo.finish() end)\n'
    patched, original = run_many([dict(rom=roms[k], script=script, frames=10, load_state=boot_to_level_1_1(roms[k]))
                                  for k in ("patched", "original")])
    assert patched.results["panel"] == original.results["panel"]
    tiles, _ = parse_panel(patched.results["panel"])
    assert all(tiles[(r, 30)] == BLANK for r in PANEL_ROWS)
