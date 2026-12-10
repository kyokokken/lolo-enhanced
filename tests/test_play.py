"""tools/play.sh opens the game in Mesen: the patched ROM, rebuilt when its sources changed, or the original;
with --room, a Lua script starts the new game in that room."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tools import bps
from tools.mesen import BOOT_INPUTS, run

ROOT = Path(__file__).resolve().parent.parent
PLAY = ROOT / "tools" / "play.sh"
BUILT = ROOT / "build" / "lolo-enhanced.nes"
ROOM_LUA = ROOT / "tools" / "room.lua"
ROOM_SCRIPT = ROOT / "build" / "room.lua"


def real_files_state() -> dict[Path, int | None]:
    """mtime of what the launcher reads and writes in the real project (None: missing)."""
    paths = [BUILT, ROOM_SCRIPT, ROOT / "rom" / "Adventures of Lolo (USA).nes",
             *sorted((ROOT / "asm").iterdir()), *sorted((ROOT / "tools").glob("*.py"))]
    return {p: p.stat().st_mtime_ns if p.exists() else None for p in paths}


@pytest.fixture(autouse=True, scope="module")
def real_project_untouched():
    """A Mesen left open reloads build/room.lua when it changes: these tests must not touch the real files."""
    before = real_files_state()
    yield
    assert real_files_state() == before


def fake_mesen(tmp_path: Path) -> tuple[dict, Path]:
    """A `mesen` first on PATH that writes its arguments, one per line, instead of opening a window."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True)
    log = tmp_path / "mesen-args"
    stub = bin_dir / "mesen"
    stub.write_text(f'#!/bin/sh\nprintf "%s\\n" "$@" > "{log}"\n')
    stub.chmod(0o755)
    env = dict(os.environ, PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}")
    return env, log


@pytest.fixture
def project(tmp_path, source_rom_path) -> Path:
    """A copy of what the launcher and the build use (asm/, tools/, rom/), so that the
    tests build, write and touch files there and never in the real project."""
    root = tmp_path / "project"
    shutil.copytree(ROOT / "asm", root / "asm")
    shutil.copytree(ROOT / "tools", root / "tools", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "rom").mkdir()
    shutil.copy(source_rom_path, root / "rom" / source_rom_path.name)
    return root


def play(project: Path, *args: str) -> list[str]:
    """Runs the copy's tools/play.sh with a fake mesen; returns the arguments mesen got."""
    runs = project.parent / "runs"
    env, log = fake_mesen(runs / str(len(list(runs.glob("*"))) if runs.exists() else 0))
    subprocess.run([project / "tools" / "play.sh", *args], env=env, cwd=project.parent, check=True,
                   capture_output=True)
    return log.read_text().splitlines()


def test_opens_the_patched_rom(project, source_rom_path):
    assert play(project) == [str(project / "build" / "lolo-enhanced.nes")]
    release = bps.decode(source_rom_path.read_bytes(), (ROOT / "patches" / "lolo-enhanced.bps").read_bytes())
    assert (project / "build" / "lolo-enhanced.nes").read_bytes() == release


def test_opens_the_original_rom(project, source_rom_path):
    assert play(project, "--original") == [str(project / "rom" / source_rom_path.name)]


def test_unknown_option_opens_nothing(tmp_path):
    env, log = fake_mesen(tmp_path)
    proc = subprocess.run([PLAY, "--orignal"], env=env, cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 2
    assert "usage" in proc.stderr
    assert not log.exists()


def test_does_not_rebuild_when_nothing_changed(project):
    play(project)
    built = project / "build" / "lolo-enhanced.nes"
    before = built.stat().st_mtime_ns
    play(project)
    assert built.stat().st_mtime_ns == before


@pytest.mark.parametrize("source", ["asm/power_counter.s", "asm/original.inc", "tools/build.py",
                                    "rom/Adventures of Lolo (USA).nes"])
def test_rebuilds_when_a_source_is_newer(project, source):
    play(project)
    built = project / "build" / "lolo-enhanced.nes"
    before = built.stat().st_mtime_ns
    os.utime(project / source, ns=(before, before + 5_000_000_000))  # edited after the last build
    play(project)
    assert built.stat().st_mtime_ns != before


@pytest.mark.parametrize("name,index", [("1-1", 0), ("5-4", 23), ("10-5", 49)])
def test_room_option_opens_the_room_script(project, name, index):
    script = project / "build" / "room.lua"
    assert play(project, "--room", name) == [str(project / "build" / "lolo-enhanced.nes"), str(script)]
    assert script.read_text() == f"local ROOM = {index}\n" + ROOM_LUA.read_text()


@pytest.mark.parametrize("args", [["--room"], ["--room", "0-1"], ["--room", "11-1"], ["--room", "5-6"],
                                  ["--room", "5"], ["--room", "5-4x"], ["--room", "23"]])
def test_bad_room_opens_nothing(tmp_path, args):
    env, log = fake_mesen(tmp_path)
    proc = subprocess.run([PLAY, *args], env=env, cwd=tmp_path, capture_output=True, text=True)
    assert proc.returncode == 2
    assert "usage" in proc.stderr
    assert not log.exists()


ROOM_CHECK = """
lolo.on_frame(2600, function()
  lolo.out("level", lolo.ram(SYM.RAM_LEVEL))
  local h = {}
  for _, x in ipairs(lolo.hearts()) do h[#h + 1] = x.row .. ":" .. x.col end
  lolo.out("hearts", table.concat(h, " "))
  lolo.out("digits", lolo.tile(19, 30) .. " " .. lolo.tile(21, 30) .. " " .. lolo.tile(23, 30))
  lolo.finish()
end)
"""


@pytest.mark.mesen
def test_room_script_starts_the_new_game_in_that_room(patched_rom):
    """From power-on, START on the title screen leads to room 5-4 instead of 1-1."""
    rom, _ = patched_rom
    res = run(rom, "local ROOM = 23\n" + ROOM_LUA.read_text() + ROOM_CHECK, 2700, inputs=BOOT_INPUTS)
    room = json.loads((ROOT / "tests" / "reference" / "levels.json").read_text())["levels"][23]
    assert res.results["level"] == "23"
    assert res.results["hearts"] == " ".join(f"{h['row']}:{h['col']}" for h in room["hearts"])
    assert res.results["digits"] == f"{0xE3} {0xE5} {0xFF}"  # bridge after 3 and after 5 hearts, third box empty
