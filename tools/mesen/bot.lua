-- Battle City: play bot for coverage logging. Load it with the MesenCE MCP tool run_lua (keep=true) after a power cycle,
-- then run_frames; save_cdl afterwards. Player 1 uses setInput, player 2 the pad variables of the game (in our
-- setup emu.setInput on port 1 overwrote player 1; the MCP tool set_input with port 1 works).
local M = emu.memType.nesInternalRam
local CHEATS_FRAMES = 7000      -- play time with endless lives, a safe base, forced power-ups and stage ends; then a normal game
local f, play, power, seed = 0, 0, 0, 99
local dir1, dir2, time1, time2, old2 = "up", 0x10, 0, 0, 0
local dirs = { "up", "down", "left", "right" }

local function r(a) return emu.read(a, M) end
local function w(a, v) emu.write(a, v, M) end
local function rnd(a, b)
  seed = (seed * 1103515245 + 12345) % 2147483648
  return a + (seed // 65536) % (b - a + 1)
end

local function step()
  f = f + 1
  if time1 <= 0 then dir1 = dirs[rnd(1, 4)] time1 = rnd(8, 70) end
  if time2 <= 0 then dir2 = 0x10 << rnd(0, 3) time2 = rnd(8, 70) end
  time1, time2 = time1 - 1, time2 - 1
  local pad = { a = (f // 3) % 4 == 0, b = false, select = false, start = false,
                up = false, down = false, left = false, right = false }
  pad[dir1] = true
  pad.start = (f % (r(0x6D) ~= 0 and 60 or 1500)) < 3               -- paused: continue soon
  if r(0x50) == 2 then pad.start = (f % 90) < 3 w(0x83, 1) end       -- title: 2 players
  emu.setInput(pad, 0)
  if r(0x46) ~= 2 and r(0x68) > 0 and r(0x50) == 0 and r(0x4C) == 1 then
    play = play + 1
    if play < CHEATS_FRAMES then
      if r(0x51) < 3 then w(0x51, 3) end                             -- lives
      if r(0x52) < 3 then w(0x52, 3) end
      if r(0x68) < 0x80 then w(0x68, 0x80) end                       -- baseState
      if play % 250 == 0 and r(0xA0) >= 0x80 and r(0xA0) < 0xE0 then -- power-up on player 1
        w(0x86, r(0x90)) w(0x87, r(0x98)) w(0x88, power % 6) w(0x62, 0)
        power = power + 1
      end
      if play % 1500 == 0 then w(0x7F, 0) w(0x80, 0) end             -- enemiesToSpawn, enemiesLeft
    end
  end
end

emu.addEventCallback(function()
  local ok, err = pcall(step)
  if not ok then emu.log(tostring(err)) end
end, emu.eventType.inputPolled)
emu.addMemoryCallback(function()                                     -- end of ReadPads
  local v = dir2 | ((f // 3) % 5 == 0 and 1 or 0)
  w(0x09, v & ~old2) w(0x07, v) old2 = v
end, emu.callbackType.exec, 0xD6B2)
