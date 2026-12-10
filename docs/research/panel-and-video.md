# Panel, video queue, flash and palettes

Symbols are in `asm/original.inc`; the executable evidence is in `tests/test_research_display.py`. See also [rooms-and-powers.md](rooms-and-powers.md).

## Video queue

- Nametable writes go through a **256-byte ring buffer** at `$0455` (`PPU_QUEUE`), write index `$25`, read index `$26`. Each entry: address high byte (bit 7 = vertical write), low byte, byte count, the bytes. `test_queue_write_appears` writes an entry from Lua and sees it in the nametable two frames later.
- The game queues with `QueueBlock` (`$DA5A`), called as `JSR` followed by a `.word` pointing to a `{width, height, tiles…}` buffer, with the address already in `$11/$12` (from `PpuAddress`, `$D881`: X = tile column, Y = tile row). With the screen off (`$06` = 0, while a room is drawn) `QueueBlock` writes straight to the PPU.
- When `$40` bytes are already waiting, `QueueBlock` waits a frame (`$DBC4`): no entry is lost.
- **NMI** (`$DC88`): sprite DMA, then `FlushQueue` (`$DBF4`) empties **up to about 48 bytes** (`CMP #$30` at `$DC02`) and leaves the rest for the next vblank. Extra entries can only slip by a frame, never run out of vblank. `tests/test_vblank_parity.py` measures the worst case with the patch's writes.

## Attributes and palettes

- `SetCellPalette` (`$D7EE`): A = palette, X and Y = tile column and row (even). It updates a RAM copy of the attribute table (`$0304`) and queues the attribute byte. Used by every cell draw (`$B5F3`), the flash (`$B942`), the ready-power cycle (`$B3A2`) and `$A257`.
- **Every cell redraw rewrites its attribute** with the type's palette (table `$BEE2`): a taken heart becomes floor (palette 1), so no stale attribute is left.
- **Background palettes**: two sets, normal (`$9A70`) and with lava (`$9A90`), differing only in palette 3 (water or lava, animated by rotating its colours). Palettes 0–2 are the same in all 50 rooms: 0 = `0f 20 07 15`, 1 = `0f 36 07 19`, 2 = `0f 37 07 17` (`test_palettes_0_to_2_fixed_in_every_room`). Hearts with shots in palette 2 look the same everywhere.

## Panel

- Map cells in column 14: shots icon (`$62`, row 4), "PW" (`$66`, row 8), three power boxes (rows 9–11, tiles 18–23, columns 28–29). The shots digit is at row 10, column 29 (`DrawShots`, `$B8F1`).
- From the start of the room each box holds the icon of its slot's power: arrow `$72`, tiles `$2C $3C $2D $3D`, palette 1; bridge `$43`, tiles `$4B $5B $4B $5B`, palette 1; hammer `$65`, tiles `$C6 $D6 $C7 $D7`, palette 2; empty slot `$64`, palette 0 (`test_power_icon_tiles`).
- A usable power's box changes palette every two frames (`PowerReadyCycle`, `$B38A`). Once the power is used, the slot is cleared and `DrawPowerBoxes` (`$B8FA`) redraws the boxes.
- Columns 30–31 next to the boxes are empty (tile `$FF`, map column 15 = `$00`, palette 0 from table `$BEE2`). No routine writes them during play, and their attribute quadrant is not the boxes' one, so the `$B38A` cycle leaves them alone. The patch writes the counter digits there and, during the flash, the palette of the cell of the 1.
- **No pause**: START does nothing in play (the game loop `$9931–$998C` does not read it; only the menus do). SELECT gives up (`$AC29` increments the death flag `$67`), so the room restarts through the death path (`test_start_does_not_pause`, `test_select_gives_up`).

## Heart flash

- It uses **attributes, not colours**: palette RAM does not change and no other cell changes attribute (`test_flash_mechanism`). `FlashHearts` (`$B91E`) walks every other cell, alternating each frame, and gives `$4C` and `$4D` hearts palette 0 or 1.
- At the power's threshold `$6B` = 2, and in the next two frames `FlashHearts` gives palette 0 to every heart left, **those with shots included**.
- The caller is at `$AFC3`–`$AFEB`, run every game step: `$6B` = `$FF` when a slot with a power is one heart away (`$5C,x` − 1 = `$87`), then `JSR FlashHearts` at `$AFE8` with A = (`$2B` / 2) AND 1 during the flash, or A = 0 in its last two frames. The patch replaces that `JSR` with a routine that calls `FlashHearts` and then, on odd frames (those of the odd cells, like map column 15), gives the same palette to the cell of the 1 of the slot that started the flash, with the same test. When the power arrives, the routine that blanks the digit gives its cell palette 0 back.
- The `$4D` test is at `$B92F` (`CMP #$4D` / `BNE $B947`): the patch jumps from there to a copy of the branch that, during the flash (`$6B` negative), gives palette 2 or 1 by bit 4 of `$2B` (16 frames each) and palette 2 in the last frames. Hearts with shots flash slower than the others and end in palette 2.
