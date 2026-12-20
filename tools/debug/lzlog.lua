-- Log every call of the LZ decompressor ($00:86F8): source (CPU and file offset) and destination.
--   emu.py ROM --out DIR --script tools/debug/lzlog.lua ...
local mem = emu.memType.snesMemory
local function rd(a) return emu.read(a, mem) end
local seen = {}
local function hook()
  local s = emu.getState()
  local sp = s["cpu.sp"]
  local dst = rd(sp + 6) << 16 | rd(sp + 5) << 8 | rd(sp + 4)
  local src = rd(sp + 9) << 16 | rd(sp + 8) << 8 | rd(sp + 7)
  local key = src .. ":" .. dst
  if seen[key] then return end
  seen[key] = true
  L.log(string.format("f%d lz src=%06X off=%06X dst=%06X", L.frame, src, L.rom_off(src), dst))
end
L.on_exec(0x0086F8, 0x0086F8, hook)
L.on_exec(0x8086F8, 0x8086F8, hook)
