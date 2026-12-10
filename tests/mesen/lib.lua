-- Helpers for the scenario scripts. tools/mesen.py prepends SYM (symbols) and this file.
lolo = {}

local out_file = assert(io.open(os.getenv("LOLO_OUT"), "w"))
local frame = 0
local frame_fns = {}

function lolo.out(key, value)
  out_file:write(key, "\t", tostring(value), "\n")
  out_file:flush()
end

-- n counts frames from when the script starts (after any loaded state).
function lolo.on_frame(n, fn)
  frame_fns[n] = frame_fns[n] or {}
  table.insert(frame_fns[n], fn)
end

function lolo.frame()
  return frame
end

emu.addEventCallback(function()
  frame = frame + 1
  local fns = frame_fns[frame]
  if fns then
    for _, fn in ipairs(fns) do fn() end
  end
end, emu.eventType.endFrame)

function lolo.tile(row, col)
  return emu.read(0x2000 + row * 32 + col, emu.memType.nesPpuMemory)
end

-- Palette (0-3) of the 16x16 quadrant holding the tile at row, col.
function lolo.attr(row, col)
  local a = emu.read(0x23C0 + (row // 4) * 8 + (col // 4), emu.memType.nesPpuMemory)
  local shift = ((row % 4) // 2) * 4 + ((col % 4) // 2) * 2
  return (a >> shift) & 3
end

function lolo.ram(addr)
  return emu.read(addr, emu.memType.nesInternalRam)
end

-- From the state saved by tools.mesen.boot_to_room_entry (just before the first
-- room loads): frames until the room is drawn and Lolo can move.
lolo.READY = 700

-- Enter room `level` (0-49) instead of the first one; start from the room-entry state.
function lolo.warp(level)
  for f = 1, 110 do
    lolo.on_frame(f, function() emu.write(SYM.RAM_LEVEL, level, emu.memType.nesInternalRam) end)
  end
end

-- Hearts in the room map, as {row, col (top-left tile), kind (cell type)}, in map order.
function lolo.hearts()
  local list = {}
  for i = 0, 16 * 14 - 1 do
    local kind = lolo.ram(SYM.RAM_MAP + i)
    if kind == SYM.CELL_HEART or kind == SYM.CELL_HEART_SHOTS then
      list[#list + 1] = {row = (i // 16) * 2, col = (i % 16) * 2, kind = kind}
    end
  end
  return list
end

-- Lolo takes the heart whose top-left tile is (row, col): he is moved onto the
-- cell, aligned, and the game's own pickup (TakeItem) runs on the next frames.
function lolo.collect_heart(row, col)
  emu.write(SYM.RAM_LOLO_X, col * 8, emu.memType.nesInternalRam)
  emu.write(SYM.RAM_LOLO_Y, row * 8, emu.memType.nesInternalRam)
end

-- Palettes of the play area's 16x16 quadrants (rows 4-25, columns 4-25), as
-- "row:col=palette" items; tools parse it with tests.patched.parse_attrs.
function lolo.play_attrs()
  local t = {}
  for r = 4, 24, 2 do
    for c = 4, 24, 2 do t[#t + 1] = r .. ":" .. c .. "=" .. lolo.attr(r, c) end
  end
  return table.concat(t, " ")
end

-- Lolo dies; the game takes a life and enters the room again.
function lolo.die()
  emu.write(SYM.RAM_DEATH, 1, emu.memType.nesInternalRam)
end

function lolo.finish()
  lolo.out("done", 1)
  out_file:close()
  emu.stop(0)
end
