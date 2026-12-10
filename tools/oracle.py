"""What each room gives, observed by playing the original in Mesen.

In every room Lolo takes the hearts one by one (lolo.collect_heart). A heart
gives shots if the shot counter grows. A power arrives when its box starts to
change palette, the original's own signal, and its kind is read from the icon
tiles in the box. Nothing here reads the shot marking or the power data: the
tests compare this reference with what the study found in the data.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from tools.mesen import boot_to_room_entry, run_many
from tools.rom import BODY_SHA1
from tools.symbols import ROOT, load_symbols

REFERENCE = ROOT / "tests" / "reference" / "levels.json"
READY = 700
STEP = 40  # frames between two hearts
MAX_HEARTS = 16
ICON_KIND = {0x2C: "arrow", 0x4B: "bridge", 0xC6: "hammer"}  # top-left tile of the box

OBSERVE = """
lolo.warp(%(level)d)
local hearts = {}
local function boxes()
  local t = {}
  for _, r in ipairs({18, 20, 22}) do t[#t + 1] = string.format("%%02x", lolo.tile(r, 28)) end
  return table.concat(t, " ")
end
lolo.on_frame(lolo.READY, function()
  hearts = lolo.hearts()
  lolo.out("n", #hearts)
  lolo.out("icons", boxes())
  local s = {}
  for i = 0, 2 do s[#s + 1] = lolo.ram(SYM.RAM_POWER_KIND + i) end
  for i = 0, 2 do s[#s + 1] = lolo.ram(SYM.RAM_POWER_AT + i) end
  lolo.out("slots", table.concat(s, " "))
end)
for i = 1, %(max)d do
  lolo.on_frame(lolo.READY + i * %(step)d, function()
    local h = hearts[i]
    if not h then return end
    local shots = lolo.ram(SYM.RAM_SHOTS)
    lolo.collect_heart(h.row, h.col)
    local seen = {{}, {}, {}}
    for f = 10, 25 do
      lolo.on_frame(lolo.frame() + f, function()
        for b, r in ipairs({18, 20, 22}) do seen[b][#seen[b] + 1] = lolo.attr(r, 28) end
      end)
    end
    lolo.on_frame(lolo.frame() + 27, function()
      local cyc = ""
      for b = 1, 3 do
        local c = 0
        for k = 2, #seen[b] do if seen[b][k] ~= seen[b][1] then c = 1 end end
        cyc = cyc .. c
      end
      lolo.out("h" .. i, string.format("%%d %%d %%02x %%d %%d %%s %%d", h.row, h.col, h.kind,
        lolo.ram(SYM.RAM_SHOTS) - shots, lolo.ram(SYM.RAM_HEARTS_TAKEN), cyc, lolo.ram(SYM.RAM_LIVES)))
    end)
  end)
end
lolo.on_frame(lolo.READY + %(end)d, function() lolo.finish() end)
"""


class OracleError(Exception):
    pass


def observe(rom: Path, levels=None) -> list[dict]:
    """Raw observations of the original, one dict per room."""
    sym = load_symbols()
    levels = list(range(sym["LEVEL_COUNT"])) if levels is None else list(levels)
    entry = boot_to_room_entry(rom)
    end = (MAX_HEARTS + 1) * STEP
    jobs = [dict(rom=rom, script=OBSERVE % dict(level=lv, max=MAX_HEARTS, step=STEP, end=end),
                 frames=READY + end + 5, load_state=entry) for lv in levels]
    observations = []
    for lv, res in zip(levels, run_many(jobs)):
        r = res.results
        if int(r["n"]) > MAX_HEARTS:
            raise OracleError(f"room {lv}: {r['n']} hearts, more than {MAX_HEARTS}")
        hearts = []
        for i in range(1, int(r["n"]) + 1):
            row, col, kind, shots, taken, cyc, lives = r[f"h{i}"].split()
            if int(lives) != 5:
                raise OracleError(f"room {lv}: Lolo died while taking heart {i}")
            hearts.append(dict(row=int(row), col=int(col), kind=int(kind, 16), shots=int(shots),
                               taken=int(taken), cycling=[c == "1" for c in cyc]))
        observations.append(dict(index=lv, icons=[int(t, 16) for t in r["icons"].split()],
                                 slots=[int(v) for v in r["slots"].split()], hearts=hearts))
    return observations


def reference(observations: list[dict]) -> dict:
    """The committed reference: only what was observed on screen and in the counters."""
    levels = []
    for o in observations:
        powers = []
        for box, tile in enumerate(o["icons"]):
            if tile not in ICON_KIND:
                continue
            after = next((h["taken"] for h in o["hearts"] if h["cycling"][box]), None)
            if after is None:
                raise OracleError(f"room {o['index']}: the power in box {box} never arrived")
            powers.append(dict(kind=ICON_KIND[tile], after=after))
        lv = o["index"]
        levels.append(dict(
            index=lv,
            name=f"{lv // 5 + 1}-{lv % 5 + 1}",
            hearts=[dict(row=h["row"], col=h["col"], shots=h["shots"]) for h in o["hearts"]],
            powers=powers,
        ))
    return dict(source_body_sha1=BODY_SHA1, levels=levels)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, default=ROOT / "rom" / "Adventures of Lolo (USA).nes")
    args = parser.parse_args()
    ref = reference(observe(args.rom))
    REFERENCE.parent.mkdir(parents=True, exist_ok=True)
    REFERENCE.write_text(json.dumps(ref, indent=1) + "\n")
    print(f"{REFERENCE}: {len(ref['levels'])} rooms")


if __name__ == "__main__":
    main()
