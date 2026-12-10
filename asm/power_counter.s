; Next to each power box, the hearts that power still needs: one digit at tile row
; 19 + 2 * slot, column 30. Blank when the slot has no power or the power has arrived.
; No variables of its own: the digit is recomputed from RAM_POWER_KIND, RAM_POWER_AT
; and RAM_HEARTS_TAKEN. When one heart is left, the 1 flashes with the hearts.

DIGIT_COLUMN = 30
DIGIT_ROW = 19                  ; row of slot 0; +2 per slot
DIGIT_PALETTE = 0               ; palette of columns 30-31 in the original (cell type $00)

.segment "HOOK_ROOM"
.assert * = DrawLivesCall, error, "HOOK_ROOM: wrong address"
        jsr     RoomStart       ; was JSR DrawLives

.segment "HOOK_HEART"
.assert * = HeartCountUp, error, "HOOK_HEART: wrong address"
        jsr     HeartTaken      ; was INC RAM_HEARTS_TAKEN / LDA RAM_HEARTS_TAKEN
        nop

.segment "HOOK_FLASH"
.assert * = FlashHeartsCall, error, "HOOK_FLASH: wrong address"
        jsr     FlashWithDigit  ; was JSR FlashHearts

.segment "UNUSED_END"

; Room just drawn: all three boxes, blank digits included.
RoomStart:
        sec
        jsr     UpdateCounters
        jmp     DrawLives       ; the replaced call, last: registers as before

; Heart taken: the replaced instructions, plus the digits that change.
HeartTaken:
        inc     RAM_HEARTS_TAKEN
        clc
        jsr     UpdateCounters
        lda     RAM_HEARTS_TAKEN
        rts

; Carry 1: all boxes; carry 0: only the digits that change.
; Keeps X and Y; uses CellBuffer and the working bytes of PpuAddress and QueueBlock.
UpdateCounters:
        txa
        pha
        tya
        pha
        lda     #0
        rol     a               ; 1 = all boxes
        pha                     ; stack: X, Y, all
        ldx     #2
@slot:  txa
        pha                     ; stack: X, Y, all, slot
        lda     RAM_POWER_KIND,x
        beq     @empty
        lda     RAM_POWER_AT,x
        sec
        sbc     RAM_HEARTS_TAKEN
        bcc     @next           ; power arrived earlier: the digit is already blank
        bne     @digit
        lda     #DIGIT_PALETTE  ; power just arrived: the cell of the flashing 1
        jsr     SetDigitPalette ; gets the original palette back
        jmp     @blank
@digit: ora     #TileDigit0     ; 1-9 hearts missing
        bne     @draw
@empty: tsx
        lda     $0102,x         ; "all"
        beq     @next
@blank: lda     #TileBlank
@draw:  sta     CellBuffer+2
        lda     #1
        sta     CellBuffer      ; width
        sta     CellBuffer+1    ; height
        pla
        pha                     ; slot
        asl     a
        adc     #DIGIT_ROW      ; carry 0: slot * 2 <= 4
        tay
        ldx     #DIGIT_COLUMN
        jsr     PpuAddress
        jsr     QueueBlock
        .word   CellBuffer
@next:  pla
        tax
        dex
        bpl     @slot
        pla                     ; "all"
        pla
        tay
        pla
        tax
        rts

; Each frame of the flash: the hearts as in the original, then the 1 next to the power
; one heart away. The digit's cell is in map column 15, an odd cell: like a heart in an
; odd cell, it changes palette on odd frames.
FlashWithDigit:
        jsr     FlashHearts     ; A = palette -> RAM_FLASH_PAL
        lda     RAM_FLASH
        bpl     @done           ; 1-2: end of the flash, the 1 is already gone
        lda     RAM_FRAME
        lsr     a
        bcc     @done           ; even frame: FlashHearts did the even cells
        ldx     #2
@slot:  lda     RAM_POWER_KIND,x ; the original's own test to start the flash
        beq     @next
        ldy     RAM_POWER_AT,x
        dey
        cpy     RAM_HEARTS_TAKEN
        bne     @next
        txa
        pha
        lda     RAM_FLASH_PAL
        jsr     SetDigitPalette
        pla
        tax
@next:  dex
        bpl     @slot
@done:  rts

; A = palette, X = slot: palette of the digit's cell (rows 18-19 + 2 * slot,
; columns 30-31). Changes X and Y.
SetDigitPalette:
        pha
        txa
        asl     a               ; carry 0: slot <= 2
        adc     #DIGIT_ROW - 1
        tay
        ldx     #DIGIT_COLUMN
        pla
        jmp     SetCellPalette
