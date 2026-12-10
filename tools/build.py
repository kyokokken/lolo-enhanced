"""Builds the patched ROM and the BPS patches from our assembly only."""

from __future__ import annotations

import argparse
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from tools import bps
from tools.areas import AREAS, Area, ld65_config
from tools.rom import HEADERS, body_offset, load_source_rom
from tools.symbols import ROOT

CC65_COMMIT = "5552824"  # tag V2.19 (it reports itself as "V2.18 - Git 5552824")
PATCH_NAMES = {"nes2": "lolo-enhanced.bps", "ines1": "lolo-enhanced-ines1.bps"}


class BuildError(Exception):
    pass


@dataclass
class BuildResult:
    rom: Path
    patches: dict[str, Path]
    changed: list[tuple[int, int]]


def _tool(args: list[str]) -> str:
    try:
        proc = subprocess.run(args, capture_output=True, text=True)
    except FileNotFoundError as e:
        raise BuildError(f"{args[0]} not found: run tools/setup-cc65.sh") from e
    if proc.returncode != 0:
        raise BuildError(f"{args[0]} failed:\n{proc.stdout}{proc.stderr}")
    return proc.stdout + proc.stderr


def _check_toolchain() -> None:
    version = _tool(["ca65", "--version"])
    if f"Git {CC65_COMMIT}" not in version:
        raise BuildError(f"cc65 V2.19 (Git {CC65_COMMIT}) needed, found: {version.strip()}")


def _check_changes(source_body: bytes, patched_body: bytes, areas: Sequence[Area]) -> list[tuple[int, int]]:
    """Every changed byte must lie in a declared area; returns the changed runs (cpu address, length)."""
    allowed = set()
    for a in areas:
        allowed.update(range(body_offset(a.start), body_offset(a.start) + a.size))
    runs: list[tuple[int, int]] = []
    for i, (old, new) in enumerate(zip(source_body, patched_body)):
        if old == new:
            continue
        if i not in allowed:
            where = f"${0x8000 + i:04X}" if i < 0x8000 else f"CHR offset {i - 0x8000:#06x}"
            raise BuildError(f"byte changed outside the declared areas at {where}")
        addr = 0x8000 + i
        if runs and runs[-1][0] + runs[-1][1] == addr:
            runs[-1] = (runs[-1][0], runs[-1][1] + 1)
        else:
            runs.append((addr, 1))
    return runs


def build(
    rom_path: Path,
    asm_dir: Path = ROOT / "asm",
    out_dir: Path = ROOT / "build",
    areas: Sequence[Area] = AREAS,
) -> BuildResult:
    rom = load_source_rom(rom_path)
    _check_toolchain()
    out_dir = Path(out_dir).resolve()
    (out_dir / "areas").mkdir(parents=True, exist_ok=True)
    body = bytearray(rom.body)

    for a in areas:
        if a.kind == "free":
            original = rom.body[body_offset(a.start):body_offset(a.start) + a.size]
            if original != b"\xFF" * a.size:
                raise BuildError(f"free area {a.name} at ${a.start:04X} holds non-$FF bytes in the original")

    obj = out_dir / "main.o"
    _tool(["ca65", "-I", str(asm_dir), "-o", str(obj), str(Path(asm_dir) / "main.s")])
    if areas:
        cfg = out_dir / "lolo.cfg"
        cfg.write_text(ld65_config(areas, out_dir))
        for a in areas:
            (out_dir / "areas" / f"{a.name}.bin").unlink(missing_ok=True)
        _tool(["ld65", "-C", str(cfg), "-o", str(out_dir / "unused.bin"), str(obj)])
        for a in areas:
            out = out_dir / "areas" / f"{a.name}.bin"
            data = out.read_bytes() if out.exists() else b""
            if a.kind == "hook" and len(data) != a.size:
                raise BuildError(f"hook {a.name}: {len(data)} of {a.size} bytes")
            body[body_offset(a.start):body_offset(a.start) + len(data)] = data

    changed = _check_changes(rom.body, bytes(body), areas)
    out_rom = out_dir / "lolo-enhanced.nes"
    out_rom.write_bytes(rom.header + bytes(body))
    patches = {}
    for kind, header in HEADERS.items():
        source, target = header + rom.body, header + bytes(body)
        patch = bps.encode(source, target)
        if bps.decode(source, patch) != target:
            raise BuildError(f"BPS round trip failed for {kind}")
        path = out_dir / PATCH_NAMES[kind]
        path.write_bytes(patch)
        patches[kind] = path
    return BuildResult(rom=out_rom, patches=patches, changed=changed)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rom", type=Path, default=ROOT / "rom" / "Adventures of Lolo (USA).nes")
    args = parser.parse_args()
    res = build(args.rom)
    print(f"ROM: {res.rom}")
    for kind, path in res.patches.items():
        print(f"patch {kind}: {path}")
    print("changed:", ", ".join(f"${a:04X}+{n}" for a, n in res.changed) or "nothing")


if __name__ == "__main__":
    main()
