-- One headless run: power on (or load PM_STATE), press PM_SEQ, shoot every distinct step, optionally save a state,
-- poke RAM and dump memory. Everything comes from environment variables set by tools/emu/drive.py:
--   PM_OUT     output dir (u<n>.png screenshots, log.txt, dumps)          PM_STATE   .mss to load first ('' = power on)
--   PM_SEQ     buttons: a,b,start,select,up,down,left,right ('none' waits one slot)
--   PM_WAIT    frames before the first press   PM_EVERY frames per slot   PM_HOLD frames a button is held
--   PM_TAIL    empty slots after the last press   PM_FRAMES run exactly this many frames (overrides the above)
--   PM_SET     "ADDR=VAL,..." CPU-bus (gameboyMemory) writes done once after the state loads; VAL decimal or 0x..,
--              ADDR:h/:w suffix = 16/32 bit    PM_POKE the same, written every frame
--   PM_SAVE_TO write a Mesen savestate here at the end   PM_DUMP  wram,vram,sram,hram,oam,rom -> <name>.bin
--   PM_SHOT    also shoot every N frames
-- loadSavestate is only legal inside an exec callback, so the state loads on the first instruction after frame 5.
local function env(name, default)
  local v = os.getenv(name)
  if v == nil or v == "" then return default end
  return v
end
local out = env("PM_OUT", ".")
local state_path = env("PM_STATE", "")
local every = tonumber(env("PM_EVERY", "30"))
local hold = tonumber(env("PM_HOLD", "4"))
local wait = tonumber(env("PM_WAIT", "10"))
local tail = tonumber(env("PM_TAIL", "3"))
local seq = {}
for s in env("PM_SEQ", ""):gmatch("[^,]+") do seq[#seq + 1] = s end
local total = tonumber(env("PM_FRAMES", "0"))
if total == 0 then total = wait + every * (#seq + tail) end
local shot_every = tonumber(env("PM_SHOT", "0"))
local mt = emu.memType

local function parse(spec)
  local list = {}
  for a, bits, v in (spec or ""):gmatch("(%x+):?(%a?)=([%w]+)") do
    list[#list + 1] = {tonumber(a, 16), bits, tonumber(v)}
  end
  return list
end
local function write(p)
  local a, bits, v = p[1], p[2], p[3]
  if bits == "h" then emu.write16(a, v, mt.gameboyMemory)
  elseif bits == "w" then emu.write32(a, v, mt.gameboyMemory)
  else emu.write(a, v, mt.gameboyMemory) end
end
local sets, pokes = parse(env("PM_SET", "")), parse(env("PM_POKE", ""))

local log = assert(io.open(out .. "/log.txt", "w"))
local function say(s) log:write(s .. "\n"); log:flush(); print(s) end
local function shot(name)
  local f = assert(io.open(out .. "/" .. name .. ".png", "wb")); f:write(emu.takeScreenshot()); f:close()
end

local frames, loaded, ref, since, n_shot = 0, state_path == "", nil, 0, 0
if not loaded then
  local f = io.open(state_path, "rb")
  if not f then say("cannot read " .. state_path); emu.stop(1); return end
  local data = f:read("a"); f:close()
  ref = emu.addMemoryCallback(function()
    if frames >= 5 and not loaded then
      loaded = true
      emu.removeMemoryCallback(ref, emu.callbackType.exec, 0, 0xFFFF)
      emu.loadSavestate(data)
      for _, p in ipairs(sets) do write(p) end
      say("state loaded " .. state_path)
    end
  end, emu.callbackType.exec, 0, 0xFFFF)
end

emu.addEventCallback(function()
  if not loaded then return end
  local press = {}
  local step = since // every  -- slot number; slot 0 is the wait
  local at = since - wait
  if at >= 0 then
    local slot = at // every + 1
    if slot <= #seq and at % every < hold and seq[slot] ~= "none" then press[seq[slot]] = true end
  end
  emu.setInput(press, 0)
end, emu.eventType.inputPolled)

-- PM_LZLOG=path: log every call of the LZ decompressor (bank 0 0x26d2) for tools/gfx/dump_graphics.py:
-- frame, C (source bank), HL (source), DE (dest), caller bank (byte at 0x4000), return address, VBK, SVBK.
local lzlog_path = env("PM_LZLOG", "")
if lzlog_path ~= "" then
  local lz = assert(io.open(lzlog_path, "w"))
  emu.addMemoryCallback(function()
    if not loaded then return end
    local s = emu.getState()
    local rd = function(a) return emu.read(a, mt.gameboyMemory) end
    local sp = s["cpu.sp"]
    lz:write(string.format("%d %02x %02x%02x %02x%02x %02x %02x%02x %02x %02x\n", since, s["cpu.c"], s["cpu.h"],
      s["cpu.l"], s["cpu.d"], s["cpu.e"], rd(0x4000), rd(sp + 1), rd(sp), rd(0xFF4F) & 1, rd(0xFF70) & 7))
    lz:flush()
  end, emu.callbackType.exec, 0x26D2, 0x26D2)
  -- the second decompressor (bank 0 0x28b0, same registers, writes straight to VRAM): lines start with "V"
  emu.addMemoryCallback(function()
    if not loaded then return end
    local s = emu.getState()
    local rd = function(a) return emu.read(a, mt.gameboyMemory) end
    local sp = s["cpu.sp"]
    lz:write(string.format("V%d %02x %02x%02x %02x%02x %02x %02x%02x %02x %02x\n", since, s["cpu.c"], s["cpu.h"],
      s["cpu.l"], s["cpu.d"], s["cpu.e"], rd(0x4000), rd(sp + 1), rd(sp), rd(0xFF4F) & 1, rd(0xFF70) & 7))
    lz:flush()
  end, emu.callbackType.exec, 0x28B0, 0x28B0)
end

-- PM_WATCH="lo-hi" (hex CPU addresses): log each write there to <out>/watch.log: frame, address, value, PC, bank.
local watch = env("PM_WATCH", "")
if watch ~= "" then
  local lo, hi = watch:match("(%x+)-(%x+)")
  lo, hi = tonumber(lo, 16), tonumber(hi, 16)
  local wl = assert(io.open(out .. "/watch.log", "w"))
  emu.addMemoryCallback(function(addr, value)
    if not loaded then return end
    local s = emu.getState()
    wl:write(string.format("%d %04x %02x pc=%04x bank=%02x hl=%02x%02x de=%02x%02x bc=%02x%02x ret=%02x%02x\n", since, addr, value,
      s["cpu.pc"], emu.read(0x4000, mt.gameboyMemory), s["cpu.h"], s["cpu.l"], s["cpu.d"], s["cpu.e"], s["cpu.b"],
      s["cpu.c"], emu.read(s["cpu.sp"] + 1, mt.gameboyMemory), emu.read(s["cpu.sp"], mt.gameboyMemory)))
    wl:flush()
  end, emu.callbackType.write, lo, hi)
end

-- PM_FORCE="bank,table,index": make the text engine (bank 0 0x1c3d) print that table entry. Needs a state whose scene
-- calls the engine every frame (dialog, text_image). The box restarts once, PM_WAIT frames into the run.
local force = {}
for v in env("PM_FORCE", ""):gmatch("[^,]+") do force[#force + 1] = tonumber(v) end
if #force == 3 then
  local started = false
  local function w(a, v) emu.write(a, v, mt.gameboyMemory) end
  emu.addMemoryCallback(function()
    if not loaded then return end
    w(0xce11, force[1]); w(0xce0f, force[2] & 0xff); w(0xce10, force[2] >> 8)
    w(0xce0b, force[3] >> 8); w(0xce0c, force[3] & 0xff)
    if since >= wait and not started then
      started = true
      w(0xce09, 1); w(0xce00, 0); w(0xce01, 0); w(0xce0a, 0); w(0xce02, 0); w(0xcf0e, 0)
    end
  end, emu.callbackType.exec, 0x1c3d, 0x1c3d)
end

local DUMPS = {wram = mt.gbWorkRam, vram = mt.gbVideoRam, sram = mt.gbCartRam, hram = mt.gbHighRam,
               oam = mt.gbSpriteRam, rom = mt.gbPrgRom}
local function dump(name)
  local t = DUMPS[name]
  if not t then say("unknown dump " .. name); return end
  local size = emu.getMemorySize and emu.getMemorySize(t) or 0
  if size == 0 then size = ({wram = 0x8000, vram = 0x4000, sram = 0x8000, hram = 0x80, oam = 0xA0, rom = 0x200000})[name] end
  local bytes = {}
  for i = 0, size - 1 do bytes[#bytes + 1] = string.char(emu.read(i, t)) end
  local f = assert(io.open(out .. "/" .. name .. ".bin", "wb")); f:write(table.concat(bytes)); f:close()
  say(string.format("dumped %s (%d bytes)", name, size))
end

-- createSavestate is only legal inside an exec callback too: save on the first instruction after the run ends.
local finishing = false
local save_ref
save_ref = emu.addMemoryCallback(function()
  if finishing then
    finishing = "saved"
    emu.removeMemoryCallback(save_ref, emu.callbackType.exec, 0, 0xFFFF)
    local path = env("PM_SAVE_TO", "")
    local f = assert(io.open(path, "wb")); f:write(emu.createSavestate()); f:close()
    say("state saved " .. path)
    say("OK " .. since .. " frames")
    emu.stop(0)
  end
end, emu.callbackType.exec, 0, 0xFFFF)

emu.addEventCallback(function()
  frames = frames + 1
  if not loaded then return end
  since = since + 1
  for _, p in ipairs(pokes) do write(p) end
  if since == 1 and env("PM_SRAM", "") ~= "" then
    local f = assert(io.open(env("PM_SRAM", ""), "rb"))
    local data = f:read("a"); f:close()
    for i = 1, #data do emu.write(i - 1, data:byte(i), mt.gbCartRam) end
  end
  if since == 1 then for _, p in ipairs(sets) do write(p) end end
  if since == 1 and env("PM_VRAMMAP", "") ~= "" then
    -- replace the 32x32 BG tile map at 0x9800 (VRAM bank 0) with the 1024 bytes of this file
    local f = assert(io.open(env("PM_VRAMMAP", ""), "rb")); local data = f:read("a"); f:close()
    for i = 1, #data do emu.write(0x1800 + i - 1, data:byte(i), mt.gbVideoRam) end
  end
  local at = since - wait
  -- one shot just before each press, and the first one before anything
  if since == wait or (at >= 0 and at % every == every - 1) then
    n_shot = n_shot + 1
    shot("u" .. n_shot)
    local slot = at // every + 1
    say(string.format("u%d frame %d next=%s", n_shot, since, seq[slot] or "-"))
  end
  if shot_every > 0 and since % shot_every == 0 then shot("f" .. since) end
  if since >= total and not finishing then
    finishing = true
    shot("end")
    for d in env("PM_DUMP", ""):gmatch("%a+") do dump(d) end
    if env("PM_SAVE_TO", "") == "" then say("OK " .. since .. " frames"); emu.stop(0) end
  end
  -- the save needs an executed instruction: none for a second means the CPU is stopped or locked up
  if finishing == true and since >= total + 60 then
    local s = emu.getState()
    say(string.format("HANG cpu stopped: pc=%04x sp=%04x bank=%02x", s["cpu.pc"], s["cpu.sp"],
      emu.read(0x4000, mt.gameboyMemory)))
    emu.stop(1)
  end
end, emu.eventType.endFrame)
