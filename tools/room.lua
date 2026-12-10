-- Debug start for `tools/play.sh --room FLOOR-ROOM`, which writes `local ROOM = <0-49>`
-- before this file. The first room the game enters (press START on the title screen)
-- is ROOM instead of 1-1; dying or giving up restarts it as usual. From then on a line
-- at the top shows the game's own counters: hearts taken / hearts in the room, and for
-- each power box still holding a power its kind and the hearts it needs.
assert(ROOM, "ROOM is not set: use tools/play.sh --room FLOOR-ROOM")

local ROOM_ENTRY = 0x98CD        -- RoomEntry: every room entry, before the room number is read
local RAM_LEVEL = 0x55
local RAM_POWER_KIND = 0x59      -- 3 boxes: 0 none, 1 arrow, 2 bridge, 3 hammer
local RAM_POWER_AT = 0x5C        -- 3 boxes: hearts taken that make the power usable
local RAM_HEARTS_TOTAL = 0x86
local RAM_HEARTS_TAKEN = 0x87
local KIND = {"arrow", "bridge", "hammer"}

local function ram(addr)
  return emu.read(addr, emu.memType.nesInternalRam)
end

local entered = false

emu.addMemoryCallback(function()
  if not entered then
    entered = true
    emu.write(RAM_LEVEL, ROOM, emu.memType.nesInternalRam)
    emu.displayMessage("Lolo", string.format("room %d-%d", ROOM // 5 + 1, ROOM % 5 + 1))
  end
end, emu.callbackType.exec, ROOM_ENTRY)

emu.addEventCallback(function()
  if not entered then return end
  local boxes = {}
  for i = 0, 2 do
    local kind = KIND[ram(RAM_POWER_KIND + i)]
    if kind then boxes[#boxes + 1] = kind .. " " .. ram(RAM_POWER_AT + i) end
  end
  emu.drawString(8, 8, string.format("hearts %d/%d  %s", ram(RAM_HEARTS_TAKEN), ram(RAM_HEARTS_TOTAL),
    table.concat(boxes, ", ")), 0xFFFFFF, 0x000000)
end, emu.eventType.endFrame)
