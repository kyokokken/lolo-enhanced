; RAM used by the patch (docs/research/free-space.md).
; The patch has no variables of its own: it recomputes everything from the game state.
NEW_RAM_START = $0000
NEW_RAM_END = $0000        ; empty range

; Working bytes (inclusive) the patch shares with the game: the original routines the
; patch calls (PpuAddress, QueueBlock) write them, and the cell buffer.
SCRATCH_ZP_START = $000F
SCRATCH_ZP_END = $0019
SCRATCH_ZP2_START = $001D
SCRATCH_ZP2_END = $001F
SCRATCH_CELL_START = $0567
SCRATCH_CELL_END = $0569
