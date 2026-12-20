-- Text coverage probe for Asameshimae Nyanko (SNES): logs every CPU read in the game's text/tilemap/OAM ranges
-- AND every DMA transfer source address ($420B write) as "TEXT <hex> f<frame>" for scripts/textcover.py.
-- Combine with warp.lua (or any route): emu.py ROM --out DIR --script tools/debug/warp.lua --script tools/debug/cover.lua
local mem = emu.memType.snesMemory
local seen = {}

local function emit(addr)
  addr = addr & 0x7FFFFF
  if seen[addr] then
    if L.text then L.text(addr) end
    return
  end
  seen[addr] = true
  L.log(string.format("TEXT %06X f%d", addr, L.frame))
end

-- CPU-read text ranges:
--   01:8318..8B47  hud_side, battle_bubble_01..08, top_box_01..11, item_name_01..07
--   04:B200..BCD1  prompt_box_01..17, hud_mode_set, hud_mode_battle
--   20:8200..9FFF  relocated Plaza/Cats/Options OAM lists and 8x8 tile_str_opt
--   7F:7400..790F  decompressed island map stage plates (LZ block 06BA4E)
local RANGES = {
  { 0x018318, 0x018B47 },
  { 0x04B200, 0x04BCD1 },
  { 0x208200, 0x209FFF },
  { 0x7F7400, 0x7F790F },
}
for _, r in ipairs(RANGES) do
  L.on_read(r[1], r[2], emit)
end

-- DMA-transferred tilemaps (banner_win 01:8000, banner_draw 01:8180, pause_box 03:A000, quit_box 03:A100,
-- battle_menu 04:A7B0): inspect active DMA channels on MDMAEN ($420B) writes.
L.on_write(0x00420B, 0x00420B, function(_, val)
  if not val or val == 0 then return end
  for ch = 0, 7 do
    if (val & (1 << ch)) ~= 0 then
      local base = 0x004300 + ch * 0x10
      local src = emu.read(base + 2, mem)
               | (emu.read(base + 3, mem) << 8)
               | (emu.read(base + 4, mem) << 16)
      local bank = (src >> 16) & 0x7F
      if bank == 0x01 or bank == 0x03 or bank == 0x04 then
        emit(src)
      end
    end
  end
end)
