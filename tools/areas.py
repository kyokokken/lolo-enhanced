"""Where our code may go: free blocks of the original program and hook sites."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Sequence


@dataclass(frozen=True)
class Area:
    name: str
    start: int
    size: int
    kind: Literal["free", "unused", "hook"]
    # free: all $FF in the original; unused: other bytes, proven never executed nor read
    # (tests/test_research_space.py); hook: original bytes replaced exactly

    @property
    def end(self) -> int:
        return self.start + self.size


# Confirmed by the study (docs/research/free-space.md).
AREAS: tuple[Area, ...] = (
    Area("UNUSED_END", 0xFF09, 241, "unused"),  # leftover bytes before the vectors
    Area("PAL_SHOTS", 0xBF2F, 1, "hook"),  # CellPalette entry of the heart with shots
    Area("FLASH_SHOTS", 0xB92F, 4, "hook"),  # the flash test of the heart with shots
    Area("HOOK_ROOM", 0x98EE, 3, "hook"),  # JSR DrawLives after the room is drawn
    Area("HOOK_HEART", 0xAFA0, 4, "hook"),  # INC/LDA of the hearts taken, in TakeItem
    Area("HOOK_FLASH", 0xAFE8, 3, "hook"),  # JSR FlashHearts, in every frame of the flash
)


def ld65_config(areas: Sequence[Area], out_dir: Path) -> str:
    memory, segments = [], []
    for a in areas:
        fill = "fill = yes, fillval = $FF" if a.kind == "free" else "fill = no"  # unused, hook: our bytes only
        memory.append(
            f'  {a.name}: start = ${a.start:04X}, size = {a.size}, '
            f'file = "{out_dir / "areas" / (a.name + ".bin")}", {fill};'
        )
        segments.append(f"  {a.name}: load = {a.name}, type = ro;")
    return "MEMORY {\n" + "\n".join(memory) + "\n}\nSEGMENTS {\n" + "\n".join(segments) + "\n}\n"
