-- Battle City: measures timings and probabilities to check the names and comments of the disassembly.
-- Pass the text of bot.lua (CHEATS_FRAMES = 20000 for enough samples) and of this file in one run_lua call (keep=true)
-- after a power cycle, run_frames about 40000, then get_script_log. The last report covers everything.
-- Results of the original ROM are in README.md ("Measured behaviour").
local DUMP_EVERY = 10000                                 -- frames between two reports
local M = emu.memType.nesInternalRam
local function r(a) return emu.read(a, M) end
local count, hist, runs, timers, last = {}, {}, {}, {}, {}
local it, frames, base_seq = 0, 0, {}
local function inc(k, n) count[k] = (count[k] or 0) + (n or 1) end
local function add(k, v) hist[k] = hist[k] or {} hist[k][v] = (hist[k][v] or 0) + 1 end
local function hook(a, fn)
  emu.addMemoryCallback(function()
    local ok, err = pcall(fn)
    if not ok then emu.log(string.format("%04X: %s", a, tostring(err))) end
  end, emu.callbackType.exec, a)
end
local function class(x)
  if x < 2 then return "player" end
  return (r(0xA8 + x) & 0xF0) == 0xA0 and "fast" or "enemy"
end
local function run(slot, group, v)                      -- how long a value stays the same, in game frames
  local o = runs[slot]
  if o and o.v == v then return end
  if o and o.ok then add(o.g .. " " .. o.v, it - o.t) end
  runs[slot] = { v = v, g = group, t = it, ok = o ~= nil }
end
local function timer(name, v)                           -- start value -> game frames until 0
  local o = timers[name]
  if v == 0 then
    if o then add(name .. " from " .. o.v0, it - o.t) end
    timers[name] = nil
  elseif not o or v > o.v then timers[name] = { v0 = v, v = v, t = it }
  else o.v = v end
end

hook(0xDBF1, function()                                 -- UpdateTanks
  it = it + 1
  for x = 0, 7 do
    local s = r(0xA0 + x)
    if s >= 0x80 and s < 0xE0 then inc((r(0x100) > 0 and "frozen " or "") .. class(x) .. " frames") end
  end
end)
hook(0xDC3D, function()                                 -- RunTankState
  local x = r(0x5A)
  local s = r(0xA0 + x)
  if s >= 0x80 and s < 0xE0 then inc((r(0x100) > 0 and "frozen " or "") .. class(x) .. " updates") end
end)
hook(0xE174, function() inc("enemy fire: tries") end)
hook(0xE178, function() inc("enemy fire: shots") end)
hook(0xDC8F, function() inc("target: tries") end)
hook(0xDC93, function() inc("target: chosen") end)
hook(0xDD1A, function() inc("blocked: tries") end)
hook(0xDD30, function() inc("blocked: turned round") end)
hook(0xE61D, function() local x = r(0x5A) inc(r(0xD6 + x) > 0 and "fast bullet: map tests" or "slow bullet: map tests") end)
hook(0xE608, function()
  local x = r(0x5A)
  if (r(0xCC + x) & 0xF0) == 0x40 then inc(r(0xD6 + x) > 0 and "fast bullet: frames" or "slow bullet: frames") end
end)
hook(0xC331, function() runs, timers, last = {}, {}, {} end) -- InitStage
hook(0xE37C, function()                                 -- SpawnTank, enemy
  if last.spawn then add(string.format("spawn gap - interval"), it - last.spawn - r(0x84)) end
  add(string.format("stage %d players %d: interval", r(0x85), r(0x83) + 1), r(0x84))
  last.spawn = it
end)
hook(0xE75F, function() local x = r(0x5A) last["hit" .. x] = r(0x101 + x) end)
hook(0xC238, function() last.tail = (last.tail or 0) + 1 end)
hook(0xC253, function()
  add(r(0x68) == 0x80 and "stage end, base intact: frames" or "stage end, base lost: frames", last.tail or 0)
  last.tail = nil
end)
for i, a in ipairs({ 0xE312, 0xE317, 0xE31C, 0xE32E, 0xE336 }) do
  hook(a, function()
    local n = #base_seq
    if n > 0 and base_seq[n][1] == i then base_seq[n][2] = base_seq[n][2] + 1 else base_seq[n + 1] = { i, 1 } end
  end)
end
local bul = {}
hook(0xC319, function()                                 -- end of UpdateGameObjects
  for x = 0, 7 do
    local s = r(0xA0 + x)
    if s >= 0xE0 or (s > 0 and s < 0x80) then run("t" .. x, "tank state", string.format("%X0", s >> 4))
    else run("t" .. x, "-", "-") end
  end
  for b = 0, 9 do
    local s, px, py = r(0xCC + b), r(0xB8 + b), r(0xC2 + b)
    local h = s >> 4
    if h > 0 and h < 4 then run("b" .. b, "bullet state", string.format("%X0", h)) else run("b" .. b, "-", "-") end
    local o = bul[b]
    if h == 4 and o and o.h == 4 and o.p == r(0xD6 + b) then
      add((o.p & 1) == 1 and "fast bullet: pixels per frame" or "slow bullet: pixels per frame", math.abs(px - o.x) + math.abs(py - o.y))
    end
    bul[b] = { h = h, x = px, y = py, p = r(0xD6 + b) }
  end
  timer("shield1", r(0x89)) timer("shield2", r(0x8A)) timer("freeze", r(0x100)) timer("shovel", r(0x45))
  timer("pickup", r(0x62)) timer("stun1", r(0x6F)) timer("stun2", r(0x70)) timer("gameOver", r(0x108))
  for x = 0, 1 do
    if last["hit" .. x] then
      add("upgrade before " .. last["hit" .. x] .. " -> after a hit", r(0x101 + x)) last["hit" .. x] = nil
    end
  end
end)

local function dump()
  emu.log("=== frames " .. frames .. ", game frames " .. it)
  local keys = {}
  for k in pairs(count) do keys[#keys + 1] = k end
  table.sort(keys)
  for _, k in ipairs(keys) do emu.log(k .. ": " .. count[k]) end
  keys = {}
  for k in pairs(hist) do keys[#keys + 1] = k end
  table.sort(keys)
  for _, k in ipairs(keys) do
    local v = {}
    for n in pairs(hist[k]) do v[#v + 1] = n end
    table.sort(v, function(a, b) return hist[k][a] > hist[k][b] end)
    local s = {}
    for i = 1, math.min(#v, 8) do s[i] = v[i] .. " x" .. hist[k][v[i]] end
    emu.log(k .. ": " .. table.concat(s, ", ") .. (#v > 8 and " ..." or ""))
  end
  local s = {}
  for i = 1, math.min(#base_seq, 12) do s[i] = base_seq[i][1] .. "x" .. base_seq[i][2] end
  emu.log("base explosion handlers: " .. table.concat(s, " "))
end
emu.addEventCallback(function()
  frames = frames + 1
  if frames % DUMP_EVERY == 0 then dump() end
end, emu.eventType.inputPolled)
