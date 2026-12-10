"""Names of the original game's addresses, shared by the assembly and the Lua tests."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_LINE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(\$[0-9A-Fa-f]+|%[01]+|\d+)\s*(;.*)?$")


def _value(text: str) -> int:
    if text.startswith("$"):
        return int(text[1:], 16)
    if text.startswith("%"):
        return int(text[1:], 2)
    return int(text)


def load_symbols(path: Path = ROOT / "asm" / "original.inc") -> dict[str, int]:
    symbols: dict[str, int] = {}
    for line in Path(path).read_text().splitlines():
        m = _LINE.match(line)
        if m:
            symbols[m.group(1)] = _value(m.group(2))
    return symbols


def lua_preamble(symbols: dict[str, int]) -> str:
    body = ", ".join(f"{name} = 0x{value:04X}" for name, value in symbols.items())
    return f"SYM = {{{body}}}\n"
