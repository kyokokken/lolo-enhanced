"""Proof that the areas our code uses are never executed nor read by the original."""

import random

import pytest

from tools.areas import AREAS
from tools.mesen import boot_to_room_entry, run_many
from tools.symbols import ROOT, load_symbols

pytestmark = pytest.mark.mesen
SYM = load_symbols()
READY = 700
CDL_DIR = ROOT / "research" / "local" / "cdl"
BUTTONS = ["up", "down", "left", "right"]


def random_inputs(seed: int, start: int, frames: int) -> list[str]:
    rnd = random.Random(seed)
    specs, f = [], start
    while f < start + frames:
        held = rnd.choice(BUTTONS)
        extra = rnd.choice(["", "", "", ",a", ",b", ",select"])
        length = rnd.randrange(4, 24)
        specs.append(f"0:{held}{extra}@{f}-{f + length}")
        f += length + rnd.randrange(1, 6)
    return specs


RANDOM_FRAMES = 800  # last key released by READY + 829, before the pickups at READY + 900


def session_inputs(level: int) -> list[str]:
    """Random keys from READY; they must end before ROOM_SESSION takes the hearts."""
    return random_inputs(100 + level, READY, RANDOM_FRAMES)


ROOM_SESSION = """
lolo.warp(LEVEL)
lolo.on_frame(lolo.READY + 900, function()
  for i, h in ipairs(lolo.hearts()) do
    lolo.on_frame(lolo.frame() + i * 20, function() lolo.collect_heart(h.row, h.col) end)
  end
end)
lolo.on_frame(lolo.READY + 1400, function() emu.write(SYM.RAM_LIVES, 1, emu.memType.nesInternalRam); lolo.die() end)
"""


def _cdl_union(paths):
    union = bytearray(32768)
    for p in paths:
        raw = p.read_bytes()
        assert raw[:5] == b"CDLv2"
        for i, b in enumerate(raw[9:9 + 32768]):
            union[i] |= b
    return union


@pytest.fixture(scope="module")
def cdl(source_rom_path):
    CDL_DIR.mkdir(parents=True, exist_ok=True)
    entry = boot_to_room_entry(source_rom_path)
    jobs, paths = [], []

    def job(name, **kw):
        path = CDL_DIR / f"{name}.cdl"
        path.unlink(missing_ok=True)
        paths.append(path)
        kw.setdefault("script", "")
        jobs.append(dict(rom=source_rom_path, extra_args=["--save-cdl", f"NesPrgRom={path}"], timeout=300, **kw))

    # title screen left alone (attract mode), then the password screen with random keys
    job("title", frames=4000)
    job("password", frames=2400, inputs=["0:start@120-125", "0:down@400-405", "0:start@420-425"]
        + random_inputs(1, 500, 1800))
    for level in range(SYM["LEVEL_COUNT"]):
        job(f"room{level:02d}", script=ROOM_SESSION.replace("LEVEL", str(level)), frames=READY + 2000,
            load_state=entry, inputs=session_inputs(level))
    run_many(jobs)
    return _cdl_union(paths)


def test_room_session_takes_the_hearts(source_rom_path):
    """The session really runs the heart pickup (TakeItem) for every heart of the room."""
    from tools.mesen import run

    script = ROOM_SESSION.replace("LEVEL", "9") + """
local picks = 0
emu.addMemoryCallback(function() picks = picks + 1 end, emu.callbackType.exec, SYM.HeartCountUp, SYM.HeartCountUp,
  emu.cpuType.nes, emu.memType.nesMemory)
lolo.on_frame(lolo.READY + 1300, function() lolo.out("picks", picks); lolo.finish() end)
"""
    res = run(source_rom_path, script, READY + 1305, load_state=boot_to_room_entry(source_rom_path),
              inputs=session_inputs(9), timeout=300).results
    assert int(res["picks"]) == 5


@pytest.mark.slow
def test_free_blocks_never_touched(cdl):
    assert sum(1 for b in cdl if b & 1) > 7000  # sanity: a real coverage
    for area in AREAS:
        if area.kind in ("free", "unused"):
            lo, hi = area.start - 0x8000, area.start - 0x8000 + area.size
            touched = [hex(0x8000 + i) for i in range(lo, hi) if cdl[i]]
            assert touched == [], f"{area.name}: {touched}"


def op_length(op: int) -> int:
    """Length of a 6502 instruction, illegal opcodes included."""
    row, col = op >> 4, op & 0x0F
    if op == 0x20 or col >= 0x0C or (col in (0x09, 0x0B) and row & 1):
        return 3
    if op in (0x00, 0x40, 0x60) or col in (0x08, 0x0A):
        return 1
    if col == 0x02 and op not in (0x82, 0xA2, 0xC2, 0xE2):
        return 1
    return 2


def executed_instructions(cdl, prg):
    """(address, opcode) of every executed instruction: each run of code bytes begins with an opcode."""
    k = 0
    while k < len(prg):
        if not cdl[k] & 1:
            k += 1
            continue
        while k < len(prg) and cdl[k] & 1:
            yield k, prg[k]
            k += op_length(prg[k])


def test_op_length():
    assert [op_length(o) for o in (0x00, 0x05, 0x20, 0x4C, 0x60, 0x8D, 0x99, 0xA2, 0xA9, 0xB9, 0xEA, 0xBD, 0x02)] \
        == [1, 2, 3, 3, 1, 3, 3, 2, 2, 3, 1, 3, 1]


@pytest.mark.slow
def test_no_executed_instruction_points_into_free_blocks(cdl, source_rom_path):
    """No executed 3-byte instruction has its operand inside a free block
    (writes to $8000-$FFFF are MMC1 register writes and are allowed)."""
    prg = source_rom_path.read_bytes()[16:16 + 32768]
    writes = {0x8D, 0x8E, 0x8C, 0x9D, 0x99}
    for k, op in executed_instructions(cdl, prg):
        if op_length(op) != 3 or k + 2 >= len(prg):
            continue
        target = prg[k + 1] | (prg[k + 2] << 8)
        for area in AREAS:
            if area.kind in ("free", "unused") and area.start <= target < area.end:
                assert op in writes, f"${0x8000 + k:04X}: {op:02X} ${target:04X}"


def test_sound_ids_stay_in_their_tables(source_rom_path):
    """The sound tables end at $FF08 (24 entries from $FEF1): every call passes an id <= 23 or 255."""
    prg = source_rom_path.read_bytes()[16:16 + 32768]
    for k in range(2, len(prg) - 2):
        if prg[k] in (0x20, 0x4C) and prg[k + 1] == 0x4B and prg[k + 2] == 0xDD:
            assert prg[k - 2] == 0xA9, f"${0x8000 + k:04X}: sound id not immediate"
            assert prg[k - 1] <= 23 or prg[k - 1] == 0xFF


def test_areas_declared():
    unused = [a for a in AREAS if a.kind == "unused"]
    assert [(a.start, a.size) for a in unused] == [(0xFF09, 241)]


PATCH_RAM = load_symbols(ROOT / "asm" / "patch_ram.inc")
SCRATCH = [(PATCH_RAM[f"{n}_START"], PATCH_RAM[f"{n}_END"]) for n in ("SCRATCH_ZP", "SCRATCH_ZP2", "SCRATCH_CELL")]


def test_patch_has_no_ram_of_its_own():
    assert PATCH_RAM["NEW_RAM_START"] == PATCH_RAM["NEW_RAM_END"] == 0


def test_new_ram_untouched_by_original(source_rom_path):
    """The patch keeps no state: the only RAM it writes are working bytes that the original
    itself rewrites while drawing (PpuAddress, QueueBlock, the cell buffer)."""
    from tools.mesen import boot_to_level_1_1, run

    watch = "\n".join(
        f"emu.addMemoryCallback(function(a) seen[a] = true end, emu.callbackType.write, {lo}, {hi}, "
        "emu.cpuType.nes, emu.memType.nesMemory)" for lo, hi in SCRATCH)
    script = f"""
local seen = {{}}
{watch}
lolo.on_frame(60, function() lolo.collect_heart(12, 24) end)
lolo.on_frame(200, function()
  local missing = {{}}
  for _, r in ipairs({{{", ".join(f"{{{lo}, {hi}}}" for lo, hi in SCRATCH)}}}) do
    for a = r[1], r[2] do if not seen[a] then missing[#missing + 1] = string.format("%04x", a) end end
  end
  lolo.out("missing", table.concat(missing, " "))
  lolo.finish()
end)
"""
    res = run(source_rom_path, script, 210, load_state=boot_to_level_1_1(source_rom_path))
    assert res.results.get("missing", "") == ""
