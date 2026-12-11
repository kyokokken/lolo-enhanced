# Lolo Enhanced

A patch for *Adventures of Lolo* (NES, USA) that takes the trial and error out of two things the game never tells you:

- **Which hearts give Magic Shots.** In the original every heart looks the same, and you find out only by taking it. Here the hearts that give shots are orange.
- **When each power arrives.** In the original the boxes under "PW" show the power, but not how many hearts it needs. Here a digit next to each box counts them down.

![Original and Lolo Enhanced side by side in room 2-4](docs/images/demo.webp)

Everything else plays as in the original. Version 1.0.

## The ROM you need

The ROM is not included: you need your own dump of *Adventures of Lolo (USA)*. Without its 16-byte header it must match:

| | |
|---|---|
| CRC32 without header | `71BF075F` |
| SHA-1 without header | `ADFE24B8CFB6411DDEA238058D027EC0458FA3C4` |

Pick the patch by the CRC32 of the whole file:

| CRC32 of the whole file | Header | Patch |
|---|---|---|
| `3D59CDDD` | NES 2.0 | `patches/lolo-enhanced.bps` |
| `D9C4CBF7` | iNES 1.0 | `patches/lolo-enhanced-ines1.bps` |

BPS patches check the ROM, so a patcher refuses the wrong file instead of making a broken game. If the CRC32 without header matches but the whole file matches neither line, only the header differs: replace the first 16 bytes with one of these in a hex editor, then apply the matching patch.

- NES 2.0: `4E 45 53 1A 02 04 10 08 50 00 00 00 00 00 00 01`
- iNES 1.0: `4E 45 53 1A 02 04 10 00 00 00 00 00 00 00 00 00`

## How to apply the patch

- **In the browser:** open [RomPatcher.js](https://www.marcrobledo.com/RomPatcher.js/), choose your ROM, choose the `.bps` file, then *Apply patch*.
- **Windows:** in [Floating IPS](https://github.com/Alcaro/Flips), *Apply Patch*, choose the `.bps` file, then your ROM, then where to save the result.
- **Command line:** `flips --apply lolo-enhanced.bps "Adventures of Lolo (USA).nes" lolo-enhanced.nes`

The patched file should match:

| Patch | CRC32 | SHA-1 |
|---|---|---|
| `lolo-enhanced.bps` | `1C2E9F22` | `A6158BAA5596C907042AF14E688DCE9958102CCB` |
| `lolo-enhanced-ines1.bps` | `F8B39908` | `6AD062C96C14AC1A78564B42A4BE085165AD09F1` |

## What the patch changes

- Hearts with shots (cell type `$4D`) use background palette 2, the rock colours. When one heart is left they flash too, but slowly (16 frames per colour, following the game's frame counter), so you can still tell them apart; they turn orange again when the power arrives.
- The digit sits in tile column 30, next to each power box. It is written when the room is drawn, while the screen is off, and through the game's video queue each time you take a heart. It is recomputed from the game's own counters: the patch keeps no state in RAM.
- When one heart is left, the 1 flashes with the hearts. It disappears when the power arrives.
- Rooms without powers look exactly as in the original.

203 bytes of the program change: 13 in the original code and data (one palette byte and four short hooks) and 190 bytes of new code in unused space before the interrupt vectors (`$FF09`–`$FFF9`). Graphics and levels are untouched.

## How it was tested

Only in the [Mesen](https://www.mesen.ca/) emulator, with automated tests that run the original and the patched game side by side in all 50 rooms. They check the palettes, the countdown (also after a death or giving up with SELECT) and the flashing 1. They also check that the patched game writes to the PPU outside vertical blank no more than the original. The game RAM must match the original at every step of the game logic, apart from the video queue, the stack, the working bytes the patch shares with the game and the palettes it changes. The frame counter is kept in step in both runs: the original has a timing race that sometimes runs a second NMI in a frame. Finally, the bytes of the new code must never be run or read by the original on the title screen, the password screen and all 50 rooms. The ending is covered only by a static check of the program. Not tested on real hardware.

## Building from source

You need Python 3.11+, [cc65](https://cc65.github.io/) V2.19 (`tools/setup-cc65.sh` builds it into `~/.local`) and, for the tests, `pytest` and `mesen-agent`, a headless front end for Mesen 2 that is not included here. Without `mesen-agent`, `python3 -m pytest -m "not mesen and not slow"` runs the build and patch tests. Put your ROM in `rom/Adventures of Lolo (USA).nes`; `rom/` and `build/` are ignored by git.

```sh
python3 -m tools.build --rom "rom/Adventures of Lolo (USA).nes"   # build/lolo-enhanced.nes and both patches
python3 -m pytest                  # fast tests
python3 -m pytest -m slow          # every room, about 40 minutes
tools/play.sh --room 5-4           # play in Mesen from room 5-4 (--original for the unpatched game)
```

The patch is in `asm/`, the build and the BPS writer are in `tools/`, and notes on the original game are in `docs/research/`.

## Notes

- This project is not affiliated with HAL Laboratory or Nintendo. *Adventures of Lolo* is their work; this repository holds only the patch and our own code, never the ROM.
- License: MIT, see `LICENSE`.
