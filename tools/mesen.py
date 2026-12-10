"""Runs the game in mesen-agent (Mesen 2, no window) with a Lua scenario."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from tools import bps
from tools.symbols import ROOT, load_symbols, lua_preamble

LOCAL = ROOT / "research" / "local"
RUN_DIR = LOCAL / "run"
STATE_DIR = LOCAL / "states"
MESEN_HOME = LOCAL / "mesen-home"
LIB = ROOT / "tests" / "mesen" / "lib.lua"

# From power-on to the first frame of level 1-1: START on the title, on the
# menu, and twice more to skip the story; 2200 frames in all (port 0).
BOOT_FRAMES = 2200
BOOT_INPUTS = ("0:start@120-125", "0:start@400-405", "0:start@700-705", "0:start@1000-1005")


class MesenError(Exception):
    pass


@dataclass
class MesenRun:
    events: list[dict]
    results: dict[str, str]


def run(
    rom: Path,
    script: str,
    frames: int,
    *,
    patch: Path | None = None,
    load_state: Path | None = None,
    save_state: Path | None = None,
    inputs: Sequence[str] = (),
    timeout: int = 120,
    extra_args: Sequence[str] = (),
) -> MesenRun:
    RUN_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=RUN_DIR) as tmp:
        lua = Path(tmp) / "scenario.lua"
        out = Path(tmp) / "results.tsv"
        lua.write_text(lua_preamble(load_symbols()) + LIB.read_text() + "\n" + script)
        out.touch()
        cmd = ["mesen-agent", str(rom), "--home", str(MESEN_HOME), "--frames", str(frames),
               "--lua", str(lua), "--lua-allow-io", "--timeout", str(timeout)]
        if patch:
            cmd += ["--patch", str(patch)]
        if load_state:
            cmd += ["--load-state", str(load_state)]
        if save_state:
            cmd += ["--save-state", str(save_state)]
        for spec in inputs:
            cmd += ["--input", spec]
        cmd += list(extra_args)
        env = dict(os.environ, LOLO_OUT=str(out))
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout + 30)
        events = [json.loads(line) for line in proc.stdout.splitlines() if line.startswith("{")]
        errors = [e["text"] for e in events if e.get("event") == "lua_log" and e.get("error_count")]
        if errors:
            raise MesenError("Lua error: " + "\n".join(errors))
        summary = next((e for e in events if e.get("event") == "summary"), None)
        if proc.returncode != 0 or summary is None or not summary.get("ok"):
            raise MesenError(f"mesen-agent failed ({proc.returncode}): {proc.stderr[-2000:]}\n{summary}")
        results = {}
        for line in out.read_text().splitlines():
            key, _, value = line.partition("\t")
            results[key] = value
        return MesenRun(events=events, results=results)


def run_many(jobs: Sequence[dict], workers: int = 8) -> list[MesenRun]:
    """Runs several scenarios at once (Mesen runs at 60 fps); results in the order of jobs.

    Each job holds the keyword arguments of run()."""
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(lambda job: run(**job), jobs))


def _rom_sha1(rom: Path, patch: Path | None) -> str:
    data = Path(rom).read_bytes()
    if patch:
        data = bps.decode(data, Path(patch).read_bytes())
    return hashlib.sha1(data).hexdigest()


ROOM_ENTRY_FRAMES = 1500  # after the menu, before the first room loads (frame ~1621)


def boot_to_room_entry(rom: Path, patch: Path | None = None) -> Path:
    """Save state just before the first room loads, for lolo.warp(level); cached per ROM."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state = STATE_DIR / f"{_rom_sha1(rom, patch)}-entry.mss"
    if not state.is_file():
        run(rom, "", ROOM_ENTRY_FRAMES, patch=patch, save_state=state, inputs=BOOT_INPUTS)
    return state


def boot_to_level_1_1(rom: Path, patch: Path | None = None) -> Path:
    """Save state at the first frame of level 1-1, reached naturally; cached per ROM."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    state = STATE_DIR / f"{_rom_sha1(rom, patch)}-1-1.mss"
    if not state.is_file():
        run(rom, "", BOOT_FRAMES, patch=patch, save_state=state, inputs=BOOT_INPUTS)
    return state
