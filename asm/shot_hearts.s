; Hearts that give shots (cell type $4D) are drawn with palette 2. When one heart is
; left for a power they flash too, but slower than the others so they stay
; recognisable: SLOW_FRAMES frames orange, SLOW_FRAMES frames in the flash colour.
; When the flash ends they are orange again.

SHOT_PALETTE = 2                ; the rock colours
FLASH_PALETTE = 1               ; the flash colour (the floor's)
SLOW_FRAMES = 16                ; one bit of RAM_FRAME: about 2 flashes a second
.assert (SLOW_FRAMES & (SLOW_FRAMES - 1)) = 0, error, "SLOW_FRAMES: not a power of two"

.segment "PAL_SHOTS"
.assert * = CellPalette + CELL_HEART_SHOTS, error, "PAL_SHOTS: wrong address"
        .byte   SHOT_PALETTE

.segment "FLASH_SHOTS"
.assert * = FlashHeartsShotsTest, error, "FLASH_SHOTS: wrong address"
        jmp     FlashShotHeart  ; was CMP #$4D / BNE FlashHeartsNext
        nop

.segment "UNUSED_END"

; A flash cell that is not a $4C: A = type, X = cell index in the map. For a $4D it
; does what the original does (tile row and column from the index, then
; SetCellPalette), with the slow flash palette instead of RAM_FLASH_PAL.
FlashShotHeart:
        cmp     #CELL_HEART_SHOTS
        bne     @next
        txa
        pha
        and     #$F0            ; cell row * 16 -> tile row (row * 2)
        lsr     a
        lsr     a
        lsr     a
        tay
        txa
        and     #$0F            ; cell column -> tile column (column * 2)
        asl     a
        tax
        lda     RAM_FLASH
        bpl     @shot           ; 1-2: end of the flash, orange again
        lda     RAM_FRAME
        and     #SLOW_FRAMES
        beq     @shot
        lda     #FLASH_PALETTE
        bne     @set
@shot:  lda     #SHOT_PALETTE
@set:   jsr     SetCellPalette
        pla
        tax
@next:  jmp     FlashHeartsNext
