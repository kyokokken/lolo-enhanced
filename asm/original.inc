; Addresses in the original game (Adventures of Lolo, USA), found by study.
; Format: NAME = $XXXX ; meaning. Evidence in docs/research/ and tests/test_research_*.py.

; --- Rooms (docs/research/rooms-and-powers.md) ---
LEVEL_COUNT = 50          ; rooms 0-49 (floor = room / 5 + 1)
RAM_LEVEL = $0055         ; current room; written before loading, it picks the room
RAM_LIVES = $0057
RAM_SHOTS = $0058         ; Magic Shots available
RAM_POWER_KIND = $0059    ; 3 slots ($59-$5B): 0 none, 1 arrow, 2 bridge, 3 hammer
RAM_POWER_AT = $005C      ; 3 slots ($5C-$5E): hearts taken that make the power usable
RAM_DEATH = $0067         ; not 0: Lolo dies (the main loop checks it at $9985)
RAM_FLASH = $006B         ; $FF: hearts flashing; 1-2: last frames of the flash
RAM_FLASH_PAL = $0051     ; palette FlashHearts gives the hearts in this frame (0 or 1)
RAM_LOLO_X = $006D        ; Lolo's position in pixels (cell = value / 16)
RAM_LOLO_Y = $006F
RAM_HEARTS_TOTAL = $0086
RAM_HEARTS_TAKEN = $0087
RAM_MAP = $0344           ; room map: 16 columns x 14 rows, one type per cell
                          ; cell (r, c) = RAM_MAP + r*16 + c, drawn at tiles (2r, 2c)
RAM_POWER_DATA = $0424    ; 3 pairs (type + $C1, threshold + $E0) read from the room data

CELL_FLOOR = $40
CELL_HEART = $4C          ; Heart Framer without shots
CELL_HEART_SHOTS = $4D    ; Heart Framer that gives 2 Magic Shots
CELL_CHEST = $4E

; --- Code ---
RoomEntry = $98CD         ; entry of every room: new game, death, next room
LoadRoomCall = $98E5      ; JSR LoadRoomData with A = RAM_LEVEL
DrawRoomCall = $98EB      ; JSR DrawRoom: draws every cell
DrawLivesCall = $98EE     ; JSR DrawLives, right after DrawRoom (power slots loaded, hearts taken = 0)
DrawLives = $B8B7         ; lives digit in the panel
LoadRoomData = $B44A
DrawRoom = $B522
DrawCellAt = $B597        ; X, Y = cell pixels; type read from RAM_MAP
DrawCellType = $B559      ; A = type, X, Y = cell pixels
TakeItem = $AF62          ; Lolo aligned on a cell: picks up hearts and shots
HeartCountUp = $AFA0      ; INC RAM_HEARTS_TAKEN / LDA RAM_HEARTS_TAKEN, after the cell is redrawn
FlashHeartsCall = $AFE8   ; JSR FlashHearts, in every frame of the flash (A = palette)
CellIndex = $B631         ; X, Y pixels -> X = index in RAM_MAP
LoadPowerSlots = $B75D    ; RAM_POWER_DATA -> RAM_POWER_KIND / RAM_POWER_AT

; --- Video (docs/research/panel-and-video.md) ---
PPU_QUEUE = $0455         ; 256-byte ring buffer: entries [high|$80 vertical, low, n, n bytes]
RAM_QUEUE_WRITE = $0025   ; write index (complete entries)
RAM_QUEUE_READ = $0026    ; read index (the NMI empties it, ~48 bytes per vblank)
RAM_RENDER_ON = $0006     ; 0: screen off, the routines write straight to the PPU
WaitNmiDone = $D9CB       ; after the wait for the NMI: start of a game logic step
AttrShadow = $0304        ; RAM copy of the attribute table (64 bytes), written by SetCellPalette
RAM_FRAME = $002B         ; counter incremented by every NMI
NMI = $DC88
FlushQueue = $DBF4        ; in the NMI
PpuAddress = $D881        ; X = tile column, Y = tile row -> $11/$12 = nametable address
QueueBlock = $DA5A        ; JSR followed by .word buffer {width, height, tiles...}, address in $11/$12
CellBuffer = $0567        ; buffer {width, height, tiles...} the original uses with QueueBlock
SetCellPalette = $D7EE    ; A = palette, X = tile column, Y = tile row (even): attribute queued
CellTileTL = $BB22        ; tables per cell type (240 entries)
CellTileTR = $BC12
CellTileBL = $BD02
CellTileBR = $BDF2
CellPalette = $BEE2
PowerIcon = $B91A         ; power kind -> cell type of its icon ($64 $72 $43 $65)
DrawPowerBoxes = $B8FA    ; redraws the three boxes (after a power is used)
DrawShots = $B8F1         ; redraws the shots digit
FlashHearts = $B91E       ; A = palette for the hearts of one cell parity
FlashHeartsShotsTest = $B92F ; CMP #$4D / BNE: here the flash includes the hearts with shots
FlashHeartsNext = $B947   ; DEX / DEX: next cell of the flash
PowerReadyCycle = $B38A   ; box of a usable power: palette changing every 2 frames
TileDigit0 = $E0          ; digits $E0-$E9
TileBlank = $FF
