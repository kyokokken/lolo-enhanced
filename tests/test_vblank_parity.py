"""The patch writes to the PPU only in vblank and changes nothing else in the game.

Both ROMs start from the same state (the original's room-entry state: Mesen fills RAM
at random on power-on, so two boots differ) and get the same inputs. RAM is compared
at every step of the game logic, right after the game's wait for the NMI.

The original re-enables the NMI inside its own code, and when that lands in vblank a
second NMI runs in the same frame. Which frames get it depends on the exact cycle
phase, which any added cycle shifts (on a console the phase is random anyway). A
second NMI advances the frame counter RAM_FRAME once more, and the flash and the
colour cycle of a ready power box follow RAM_FRAME. To compare the two games and not
the race, both runs set RAM_FRAME at each step to its first value plus the steps done.
"""

import json

import pytest

from tests.test_research_space import READY, ROOM_SESSION, session_inputs
from tools.mesen import boot_to_room_entry, run_many
from tools.oracle import REFERENCE
from tools.symbols import ROOT, load_symbols

pytestmark = pytest.mark.mesen
SYM = load_symbols()
PATCH_RAM = load_symbols(ROOT / "asm" / "patch_ram.inc")
LEVELS = json.loads(REFERENCE.read_text())["levels"]
SHADOW = (SYM["AttrShadow"], SYM["AttrShadow"] + 63)
SESSION_FRAMES = READY + 2000

# RAM that may differ: the video queue and its indices (the patch adds entries), the
# working bytes the patch shares (asm/patch_ram.inc), the stack (the patch calls deeper),
# and two bytes checked on their own: RAM_FRAME and the attribute shadow.
EXCLUDED = [
    (SYM["PPU_QUEUE"], SYM["PPU_QUEUE"] + 0xFF),
    (SYM["RAM_QUEUE_WRITE"], SYM["RAM_QUEUE_WRITE"] + 3),
    (PATCH_RAM["SCRATCH_ZP_START"], PATCH_RAM["SCRATCH_ZP_END"]),
    (PATCH_RAM["SCRATCH_ZP2_START"], PATCH_RAM["SCRATCH_ZP2_END"]),
    (PATCH_RAM["SCRATCH_CELL_START"], PATCH_RAM["SCRATCH_CELL_END"]),
    (0x01C0, 0x01FF),
    (SYM["RAM_FRAME"], SYM["RAM_FRAME"]),
    SHADOW,
]

PROBE = """
local skip = {}
for _, r in ipairs({%(excluded)s}) do for a = r[1], r[2] do skip[a] = true end end
local nmis, step, base = 0, 0, nil
emu.addMemoryCallback(function() nmis = nmis + 1 end, emu.callbackType.exec, SYM.NMI, SYM.NMI,
  emu.cpuType.nes, emu.memType.nesMemory)
emu.addMemoryCallback(function()
  step = step + 1
  local h = 2166136261
  for a = 0, 0x7FF do
    if not skip[a] then h = ((h ~ emu.read(a, emu.memType.nesInternalRam)) * 16777619) & 0xFFFFFFFF end
  end
  local sh, shots = {}, {}
  for a = %(shadow_lo)d, %(shadow_hi)d do sh[#sh + 1] = string.format("%%02x", lolo.ram(a)) end
  for i = 0, 16 * 14 - 1 do
    if lolo.ram(SYM.RAM_MAP + i) == SYM.CELL_HEART_SHOTS then shots[#shots + 1] = string.format("%%02x", i) end
  end
  lolo.out("s" .. step, string.format("%%d %%d %%d %%08x %%s %%02x %%s", lolo.frame(), nmis, lolo.ram(SYM.RAM_FRAME), h,
    table.concat(sh), lolo.ram(SYM.RAM_FLASH), #shots > 0 and table.concat(shots, ",") or "-"))
  base = base or lolo.ram(SYM.RAM_FRAME)
  emu.write(SYM.RAM_FRAME, (base + step) & 0xFF, emu.memType.nesInternalRam)  -- no NMI race (docstring)
end, emu.callbackType.exec, SYM.WaitNmiDone, SYM.WaitNmiDone, emu.cpuType.nes, emu.memType.nesMemory)
local writes, bad, first = 0, 0, ""
emu.addMemoryCallback(function(addr)
  writes = writes + 1
  local s = emu.getState()
  local sl = s["ppu.scanline"]
  if (s["ppu.mask.backgroundEnabled"] or s["ppu.mask.spritesEnabled"]) and (sl < 240 or sl >= 261) then
    bad = bad + 1
    if first == "" then first = string.format("f%%d sl%%d $%%04x pc=%%04x", lolo.frame(), sl, addr, s["cpu.pc"]) end
  end
end, emu.callbackType.write, 0x2006, 0x2007, emu.cpuType.nes, emu.memType.nesMemory)
lolo.on_frame(%(last)d, function() lolo.out("ppu", writes .. " " .. bad .. " " .. first) end)
""" % dict(excluded=", ".join(f"{{{lo}, {hi}}}" for lo, hi in EXCLUDED), shadow_lo=SHADOW[0],
           shadow_hi=SHADOW[1], last=SESSION_FRAMES - 2)


@pytest.fixture(scope="module")
def roms(patched_rom, source_rom_path):
    return {"patched": patched_rom[0], "original": source_rom_path}


@pytest.fixture(scope="module")
def start(source_rom_path):
    """The same start state for both ROMs."""
    return boot_to_room_entry(source_rom_path)


@pytest.fixture(scope="module")
def sessions(roms, start):
    """Every room with the inputs of test_research_space (random keys, every heart, death until game over)."""
    jobs = [dict(rom=roms[k], script=ROOM_SESSION.replace("LEVEL", str(lv["index"])) + PROBE,
                 frames=SESSION_FRAMES, load_state=start, inputs=session_inputs(lv["index"]),
                 timeout=900)
            for lv in LEVELS for k in ("patched", "original")]
    res = run_many(jobs)
    return {lv["index"]: (res[2 * i].results, res[2 * i + 1].results) for i, lv in enumerate(LEVELS)}


def steps(results):
    return [results[f"s{n}"].split() for n in range(1, 1 + sum(1 for k in results if k.startswith("s")))]


def quadrant(row, col):
    """(byte of the attribute table, shift) of the 16x16 quadrant holding tile (row, col)."""
    return (row // 4) * 8 + col // 4, ((row % 4) // 2) * 4 + ((col % 4) // 2) * 2


DIGIT_QUADRANTS = {quadrant(row, 30) for row in (19, 21, 23)}  # the power counter's digits


def shot_quadrants(cells: str) -> set[tuple[int, int]]:
    """The probe's list of map cells holding a heart with shots ("-": none) -> their quadrants."""
    if cells == "-":
        return set()
    return {quadrant(2 * (i // 16), 2 * (i % 16)) for i in (int(c, 16) for c in cells.split(","))}


def shadow_ok(patched: str, original: str, flash: int = 0, shots: set = frozenset()) -> bool:
    """Shadow attributes differ from the original only where the patch
    - draws a heart with shots (quadrants `shots`) in palette 2, or in palette 1 while the hearts
      flash and in the last frames of the flash (RAM_FLASH `flash` not 0), and the original 0 or 1;
    - flashes a digit 1 next to a power (palette 0 or 1) while the hearts flash (`flash`
      negative), and the original has palette 0."""
    for i in range(0, len(patched), 2):
        p, o = int(patched[i:i + 2], 16), int(original[i:i + 2], 16)
        for shift in (0, 2, 4, 6):
            qp, qo = (p >> shift) & 3, (o >> shift) & 3
            where = (i // 2, shift)
            shot = where in shots and qo in (0, 1) and (qp == 2 or (qp == 1 and flash != 0))
            digit = where in DIGIT_QUADRANTS and flash >= 0x80 and qo == 0 and qp in (0, 1)
            if qp != qo and not shot and not digit:
                return False
    return True


def test_shadow_ok():
    heart = shot_quadrants("00")  # a heart with shots in map cell 0: byte 0, bits 0-1
    assert heart == {(0, 0)} and shot_quadrants("-") == set()
    assert shot_quadrants("00,4d") == {(0, 0), quadrant(8, 26)}
    assert shadow_ok("aa", "aa") and shadow_ok("02", "00", shots=heart) and shadow_ok("02", "01", shots=heart)
    assert not shadow_ok("02", "00")  # palette 2 only on a heart with shots
    assert not shadow_ok("08", "04", shots=heart)  # only on its own quadrant
    assert shadow_ok("01", "00", flash=0xFF, shots=heart) and shadow_ok("01", "00", flash=1, shots=heart)
    assert not shadow_ok("01", "00", shots=heart)  # palette 1 only while the hearts flash
    assert not shadow_ok("03", "00", flash=0xFF, shots=heart) and not shadow_ok("00", "02", shots=heart)
    assert DIGIT_QUADRANTS == {(39, 6), (47, 2), (47, 6)}
    digit = "00" * 39 + "40" + "00" * 7 + "44" + "00" * 16  # palette 1 at all three digits
    assert len(digit) == 128 and shadow_ok(digit, "00" * 64, flash=0xFF)
    assert not shadow_ok(digit, "00" * 64) and not shadow_ok(digit, "00" * 64, flash=1)  # only while flashing
    assert not shadow_ok("00" * 39 + "c0" + "00" * 24, "00" * 64, flash=0xFF)  # palette 0 or 1 only
    assert not shadow_ok("00" * 39 + "10" + "00" * 24, "00" * 64, flash=0xFF)  # only the digits' quadrants


@pytest.mark.slow
def test_no_ppu_write_outside_vblank(sessions):
    for index, (patched, original) in sessions.items():
        p_writes, p_bad, *p_first = patched["ppu"].split(" ", 2)
        o_writes, o_bad, *_ = original["ppu"].split(" ", 2)
        assert int(p_writes) > 0
        assert int(p_bad) <= int(o_bad), (index, p_first)


@pytest.mark.slow
def test_ram_parity(sessions):
    for index, (patched, original) in sessions.items():
        p_steps, o_steps = steps(patched), steps(original)
        assert len(p_steps) == len(o_steps) > 2000, index
        for (pf, pn, pc, ph, ps, pflash, pshots), (of, on, oc, oh, os_, oflash, oshots) in zip(p_steps, o_steps):
            where = (index, "frame", of)
            assert ph == oh, where
            assert (pflash, pshots) == (oflash, oshots), where  # also in the hash: here they are read
            assert shadow_ok(ps, os_, int(oflash, 16), shot_quadrants(oshots)), where


def test_worst_case_frame(roms, start):
    """Room 9 (arrow after 3 hearts): the third heart is the one with shots, so one pickup
    redraws the cell, gives 2 shots, ends the flash and brings the power. The heart with shots
    is taken at PICK, when it shows palette 2 in its slow flash: palette 1 on its cell can then
    only be the floor. PICK - 60 is a multiple of 4, so the plain hearts' flash and the colour
    cycle of the ready power box are in the same phase as when this test took it at 60."""
    PICK = 76
    room = next(lv for lv in LEVELS if lv["index"] == 9)
    assert room["powers"] == [{"kind": "arrow", "after": 3}]
    plain = [h for h in room["hearts"] if not h["shots"]][:2]
    shot = next(h for h in room["hearts"] if h["shots"])
    r, c = shot["row"], shot["col"]
    script = f"""
lolo.warp(9)
lolo.on_frame(lolo.READY, function() lolo.collect_heart({plain[0]["row"]}, {plain[0]["col"]}) end)
lolo.on_frame(lolo.READY + 30, function() lolo.collect_heart({plain[1]["row"]}, {plain[1]["col"]}) end)
lolo.on_frame(lolo.READY + {PICK}, function() lolo.collect_heart({r}, {c}) end)
for f = lolo.READY + {PICK}, lolo.READY + {PICK + 15} do
  lolo.on_frame(f, function()
    local t = {{}}
    for a = 0x23C0, 0x23FF do t[#t + 1] = string.format("%02x", emu.read(a, emu.memType.nesPpuMemory)) end
    lolo.out("f" .. (f - lolo.READY - {PICK}), string.format("%02x %02x %02x %d ", lolo.tile({r}, {c}), lolo.tile(10, 29),
      lolo.tile(19, 30), lolo.attr({r}, {c})) .. table.concat(t))
  end)
end
lolo.on_frame(lolo.READY + {PICK + 16}, function() lolo.finish() end)
"""
    patched, original = (res.results for res in run_many(
        [dict(rom=roms[k], script=script, frames=READY + PICK + 20, load_state=start) for k in ("patched", "original")]))
    frames = range(16)

    def first(results, test):
        return next(f for f in frames if test(results[f"f{f}"].split()))

    for label, test in [("cell", lambda v: v[0] != "40"), ("shots", lambda v: v[1] == "e2"),
                        ("floor palette", lambda v: v[3] == "1")]:
        assert first(patched, test) == first(original, test), label
    cell = first(original, lambda v: v[0] != "40")
    assert all(patched[f"f{f}"].split()[3] == "2" for f in range(cell)), "the heart with shots is orange before"
    for f in frames:
        p, o = patched[f"f{f}"].split(), original[f"f{f}"].split()
        assert p[:2] == o[:2], f
        if f >= cell:
            assert p[4] == o[4], f  # whole attribute table, the flash reset included
    assert patched["f0"].split()[2] == "e1"  # one heart missing before the pickup
    assert first(patched, lambda v: v[2] == "ff") <= cell + 1
