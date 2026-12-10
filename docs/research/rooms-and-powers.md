# Rooms, hearts, shots and powers

ROM: *Adventures of Lolo* (USA), body SHA-1 `adfe24b8cfb6411ddea238058d027ec0458fa3c4`. Symbols are in `asm/original.inc`; the executable evidence is in `tests/test_research_levels.py`.

Starting point: the [Data Crystal RAM map](https://datacrystal.tcrf.net/wiki/Adventures_of_Lolo/RAM_map). Everything below was checked in Mesen or in the code; corrections to the map are marked.

## Rooms

- **50 rooms** (`LEVEL_COUNT`), numbered 0–49 in `RAM_LEVEL` (`$55`). Floor = room / 5 + 1, room in the floor = room mod 5 + 1.
- Every room entry goes through `RoomEntry` (`$98CD`): new game (from `$98B8`, which sets 5 lives), death (`JMP $98CD` at `$9999`) and next room (`$99DC`, `$99ED`, after `INC $55`). Game over goes to `$9315`, and a new game or a password leads back to `RoomEntry`.
- `RoomEntry` loads the room data (`$98E5`: `LDA $55` / `JSR LoadRoomData`), clears the objects (`$B656`) and draws every cell (`$98EB`: `JSR DrawRoom`). `LoadRoomData` (`$B44A`) and `DrawRoom` (`$B522`) have no other callers.
- **Room warp for the tests**: write the room number to `$55` before the room loads, in the 110 frames after the state saved by `boot_to_room_entry`. The room is playable 700 frames after that state (`lolo.READY`). Room 0 reached this way is identical, nametable included, to the one reached by playing (`test_warp_level_0_matches_natural_1_1`).

## Room map

- `RAM_MAP` (`$0344`): 16 columns × 14 rows, one byte per cell holding its **type**. Cell (r, c) = `$0344 + 16r + c`, drawn at tiles (2r, 2c) of nametable `$2000`. Column 14 is the panel: shots `$62` on row 4, "PW" `$66` on row 8, the power boxes on rows 9–11.
- After the map, from `$0424`, come the power data (`RAM_POWER_DATA`): three pairs (type + `$C1`, threshold + `$E0`), read by `LoadPowerSlots` (`$B75D`).
- Useful types: `$40` floor, `$4C` heart without shots, `$4D` heart with 2 shots, `$4E` chest. *Correction to Data Crystal*: `$0D` is the beige rock and `$0E` the tree.
- Drawing a cell (`DrawCellAt`, `$B597`; `DrawCellType`, `$B559` with the type in A) reads four tiles from `$BB22`, `$BC12`, `$BD02`, `$BDF2` and the palette from `$BEE2`, all indexed by type. **Every redraw of a cell also rewrites its attribute.**

| type | tiles | palette |
|---|---|---|
| `$40` floor | `$90 $90 $90 $90` | 1 |
| `$4C` heart | `$40 $50 $41 $51` | 0 |
| `$4D` heart with shots | `$40 $50 $41 $51` | 0 (byte at `$BF2F`) |
| `$4E` chest | `$20 $30 $21 $31` | 0 |
| `$72` arrow icon | `$2C $3C $2D $3D` | 1 |
| `$43` bridge icon | `$4B $5B $4B $5B` | 1 |
| `$65` hammer icon | `$C6 $D6 $C7 $D7` | 2 |
| `$64` empty box | `$A2 $B2 $A3 $B3` | 0 |

## Hearts and shots

- `RAM_HEARTS_TOTAL` (`$86`), `RAM_HEARTS_TAKEN` (`$87`), `RAM_SHOTS` (`$58`).
- Pickup (`TakeItem`, `$AF62`): when Lolo is aligned to the grid, the game reads the cell type under him. A `$4D` plays sound `$0D`, adds 2 to `$58` (unless negative) and redraws the shots digit (`$B8F1`); a `$4C` plays sound `$00`. Then the cell becomes `$40` and is redrawn with the floor's palette 1, and `$87` goes up by one; when it reaches `$86` the chest opens (type `$4F`).
- **Which hearts give shots is the `$4D` type in the map**, from the room data. In room 1-1 it is the heart at tiles (12,24); the one at (6,12) gives none.
- **Pickup in the tests** (`lolo.collect_heart`): write `$6D`/`$6F` with the heart's aligned position and let the game's own routine take it.

## Powers

- Three slots: kind in `RAM_POWER_KIND` (`$59–$5B`: 0 none, 1 arrow, 2 bridge, 3 hammer), threshold in `RAM_POWER_AT` (`$5C–$5E`), loaded on every room entry. *Correction to Data Crystal*: `$59–$5B` are the room's powers, present from the start, not "powers obtained".
- The icons are in the map (column 14, rows 9–11; `$B786`): **the panel shows which powers the room has from the start**. Kind → icon: table `$B91A` = `$64 $72 $43 $65`.
- A power is **usable** when `$87 ≥ threshold` (`$B2E3`). From then on its box cycles through the four palettes, changing every two frames (`$B38A`). Once used, the slot goes back to 0 (`$B374`) and the boxes are redrawn (`$B8FA`).
- **Heart flash** (`$B91E`, called from `TakeItem`): when `$87` = threshold − 1 for a slot, `RAM_FLASH` (`$6B`) becomes `$FF`. While it is negative, every frame half of the hearts (`$4C` and `$4D`, one cell parity per frame) get palette 0 or 1 in turn. At the threshold `$6B` = 2 and sound `$0E` plays; in the next two frames every heart **goes back to palette 0**.

### Powers per room

| room | floor-room | powers (threshold) | hearts |
|---|---|---|---|
| 8 | 2-4 | hammer (7) | 9 |
| 9 | 2-5 | arrow (3) | 5 |
| 10 | 3-1 | bridge (5) | 8 |
| 18 | 4-4 | bridge (3) | 4 |
| 21 | 5-2 | arrow (4) | 8 |
| 23 | 5-4 | bridge (3), bridge (5) | 9 |
| 28 | 6-4 | bridge (3) | 4 |
| 33 | 7-4 | arrow (3), arrow (4) | 10 |
| 34 | 7-5 | arrow (3), arrow (7) | 8 |
| 35 | 8-1 | hammer (5) | 5 |
| 43 | 9-4 | bridge (3) | 4 |
| 47 | 10-3 | hammer (7) | 7 |
| 48 | 10-4 | hammer (4) | 5 |

At most 2 powers per room and thresholds up to 7: **one digit is always enough**. The reference used by the tests, observed by playing rather than read from the data, is `tests/reference/levels.json`.

## Death

If `$67` is not 0, the main loop (`$9985`) plays the death animation, takes a life (`$57`) and enters the room again through `RoomEntry`, or goes to game over. `lolo.die()` writes `$67 = 1`. After the new entry, hearts taken and cells are as at the start (`test_die_restarts_room`).

## What this means for the patch

1. **Hearts with shots in palette 2**: the byte at `$BF2F` (palette of type `$4D`) set to 2. Room drawing and every cell redraw use it; a taken heart becomes floor with palette 1.
2. **The flash**: `$B91E` gives `$4D` hearts palette 0 or 1 and leaves them in palette 0. The test for `$4D` at `$B92F` now jumps to a copy of the branch that picks the palette from `$6B` and bit 4 of `$2B`: 16 frames in palette 2, 16 in palette 1, palette 2 at the end.
3. **Counter**: the icons are already there and the original cycles their palette when the power is ready; the patch adds the number of hearts missing next to each box and clears it at the threshold.
