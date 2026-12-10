# Free space and RAM

Executable evidence: `tests/test_research_space.py`. Declared areas: `tools/areas.py`.

## The `$FF` runs are not free

The program has 18 runs of `$FF` (915 bytes, the largest 185 bytes at `$87CD`). Checked against the [Data Crystal ROM map](https://datacrystal.tcrf.net/wiki/Adventures_of_Lolo_(NES)/ROM_map), **they all lie inside uncompressed full-screen maps**, where `$FF` is the blank tile:

| runs | screen (file offset) |
|---|---|
| `$8378` | Lala's capture, map 1 (`$02F6`) |
| `$87B2` to `$89CA` | Lala's capture, map 2 (`$06F8`, 964 bytes) |
| `$8D50` to `$9027` | title screen (`$0CBA`) |
| `$9BD7` to `$9C25` | castle (`$1B63`, 964 bytes) |

Code written there would show up as garbage in those scenes.

## The block used: `$FF09–$FFF9` (241 bytes)

Before the vectors (`$FFFA`) there is a stretch with the pattern of never-programmed memory: alternating 16-byte rows, almost all `$00` or almost all `$FF`. It holds neither code nor tables:

1. **The tables before it end earlier.** The three sound effect tables (`$FEA9` pointers, `$FED9` channels, `$FEF1` priorities) have 24 entries; the last one ends at `$FF08`. Every call to `PlaySound` (`$DD4B`) passes an immediate between 0 and 23, or 255, which stops everything without reading the tables (`test_sound_ids_stay_in_their_tables`).
2. **No executed instruction points into it.** Instructions are decoded from their start along the code paths of the CDL. The only exceptions are the `STA $FFF9` writes (`$DA23`–`$DA33`), which are writes to the MMC1 mapper register, not reads (`test_no_executed_instruction_points_into_free_blocks`).
3. **No byte of it is run or read in play** (`test_free_blocks_never_touched`). Mesen's CDL was recorded over 52 sessions: the title screen left running (4000 frames), the password screen with random keys, and all 50 rooms with 800 frames of random keys, then, keys released, every heart taken (chest open) and death with one life left, then game over.

The ending and the final boss are not covered by the CDL; for them the static check of point 2 applies.

The build treats the area as `unused`: it writes only the bytes of our code and leaves the rest as it is.

## RAM

The patch **has no variables of its own** (`asm/patch_ram.inc`: empty range); it recomputes the digits from the game's counters every time. It shares only working bytes that the original routines it calls write anyway, and `test_new_ram_untouched_by_original` checks that the original rewrites them all while drawing:

- `$0F–$19` and `$1D–$1F`, used by `PpuAddress` and `QueueBlock`;
- `$0567–$0569`, the cell buffer.

The RAM comparison with the original (`tests/test_vblank_parity.py`) leaves them out, with the stack page and the video queue.

## Space used

- **one data byte**: palette of type `$4D` at `$BF2F`;
- **four bytes in the flash** at `$B92F`;
- **three hooks** of 3, 4 and 3 bytes (`$98EE` after the room is drawn, `$AFA0` when a heart is taken, `$AFE8` the call to the flash);
- **190 bytes of code**, out of 241.
