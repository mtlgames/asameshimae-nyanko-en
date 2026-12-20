-- Debug warp for Asameshimae Nyanko (SNES). From a cold boot: play the scene's menu route and write its RAM at
-- fixed frames (stage, cleared stages, match end). No savestates, no user save.
--   emu.py ROM --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='match_s3'" --frames 3000 --sheet
--   scene_states.py regen tools/debug/scenes.tsv ... also passes SCENE_FLAG/SCENE_VAL and checks SCENE_OK.
-- RAM map (docs/re/ram.md): $1141 stage bit (bit0 = stage 1 .. bit7 = stage 8, 0 = final stage), $1143 cleared
-- stages, $1147 players (1/2), $0665/$0666 points (left/right), $0667/$0668 cats left; $0667 = 0 ends the set and
-- the points decide ($0665 > $0666: left side wins = $0681 1). $0683 stage block bank (07-0F), $76 top state
-- ($80 ending), $74 menu/sub state.

local mem = emu.memType.snesMemory
local function peek(a) return emu.read(a, mem) end
local function poke(a, v) emu.write(a, v, mem) end

-- Routes: "frames buttons" steps separated by ";" (emu.py route format).
local BOOT = "600 -;4 start;300 -;4 start;300 -"          -- plaza sign, first menu (frame ~1210)
local START = BOOT .. ";4 a;200 -"                         -- ゲームをはじめる / パスワード
local CATS = START .. ";4 a;200 -"                         -- one-player cat select (frame ~1415)
local MAP = CATS .. ";4 a;200 -"                           -- island map (frame ~1620)
local MATCH = MAP .. ";4 a;400 -"                          -- match intro, then the first-move roulette
local function rep(step, n) local t = {} for i = 1, n do t[i] = step end return table.concat(t, ";") end
local ROULETTE = MATCH .. ";4 a;200 -"                     -- roulette stopped, Ⓐだよ!! waits for A (~2430)
local CATS2 = BOOT .. ";4 down;30 -;4 a;200 -"             -- two-player cat select
local MAP2 = CATS2 .. ";4 a;200 -"
local MATCH2 = MAP2 .. ";4 a;400 -"
local ROULETTE2 = MATCH2 .. ";4 a;200 -"
local OPTIONS = BOOT .. ";4 down;30 -;4 down;30 -;4 a;300 -"

local STAGE_BIT = { 0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80 }
local AT_STAGE = 1500   -- during cat select: after ゲームをはじめる clears $1143, before the map reads $1141
local AT_END = 2500     -- board play: end the set
local function stage_pokes(n)  -- stage n (1-8) with every earlier stage cleared; n = 9: the final stage
  if n == 9 then return { [0x7E1141] = 0x00, [0x7E1143] = 0xFF } end
  return { [0x7E1141] = STAGE_BIT[n], [0x7E1143] = STAGE_BIT[n] - 1 }
end
local END = { [0x7E0667] = 0 }  -- no cats left: the set ends at the next check
local WIN, LOSE, DRAW = { 30, 1 }, { 1, 30 }, { 5, 5 }  -- points (left, right) as the set end compares them

-- scene = { route = ROUTE, pokes = { {frame, {addr = val}}, ... },
--   play = true: after the route keep pressing A (moves, dialogs) and X/Y/B, empty $0667 at AT_END, stop at the
--          set end ($00:C5FA) so its result screen stays,
--   points = {left, right}: the points the set end compares (the game recounts them from the board, so they are
--          written as it reads them), after = ROUTE (queued at the set end),
--   p2 = true: pad 2 gets pad 1's buttons (two-player screens wait for the other side) }
-- options $1146 03 -> 02 (bit0 guessed to be ルール バトル): with it the forced set end lands; without it a battle
-- loop (ひきわけ! もういっかい) held the 1P result scenes
local NOBATTLE = { 900, { [0x7E1146] = 0x02 } }
local PLAY = { route = ROULETTE, play = true, pokes = { NOBATTLE } }
local PLAY2 = { route = ROULETTE2, play = true, p2 = true, pokes = { NOBATTLE } }
local function with(base, t) local r = {} for k, v in pairs(base) do r[k] = v end for k, v in pairs(t) do r[k] = v end return r end
local SCENES = {
  title = { route = "600 -;4 start;200 -" },
  plaza = { route = BOOT },
  plaza_start = { route = START },
  password = { route = START .. ";4 down;30 -;4 a;300 -" },
  options = { route = OPTIONS },
  options_edit = { route = OPTIONS .. ";4 a;120 -" },
  options_com_desc = { route = OPTIONS .. ";4 down;60 -" },
  options_com = { route = OPTIONS .. ";4 down;30 -;4 a;120 -" },
  options_rules_desc = { route = OPTIONS .. ";4 right;60 -" },
  options_rules = { route = OPTIONS .. ";4 right;30 -;4 a;120 -" },
  options_solo = { route = OPTIONS .. ";4 right;30 -;4 down;30 -;4 a;120 -" },
  options_return = { route = OPTIONS .. ";4 right;60 -;4 down;60 -;4 down;60 -" },
  cats = { route = CATS },
  cats_2p = { route = CATS2 },
  map_2p = { route = MAP2 },
  match_2p = { route = ROULETTE2, p2 = true },
  win_2p = with(PLAY2, { points = WIN }),
  lose_2p = with(PLAY2, { points = LOSE }),
  draw_2p = with(PLAY2, { points = DRAW }),
  roulette = { route = MATCH .. ";200 -" },
  battle = { route = ROULETTE .. ";4 a;150 -;500 -", start_battle = true },
  pause = { route = ROULETTE .. ";4 a;150 -;4 start;60 -" },
  quit_prompt = { route = ROULETTE .. ";4 a;150 -;4 select;60 -" },  -- ゲームをやめる? はい いいえ
  item_use = { route = MATCH .. ";200 -", pokes = { { 900, { [0x7E1146] = 0x00 } } }, open_item = true },
  item_pickup = { route = MATCH .. ";200 -", pokes = { { 900, { [0x7E1146] = 0x00 } } }, open_item = true, pickup_item = 1 },
  cat_out = { route = MATCH .. ";200 -", pokes = { { 900, { [0x7E1146] = 0x0C } } }, open_item = true, after_item = "40 -;4 right;40 -;4 a;40 -;4 up;25 -;4 up;25 -;4 left;25 -;4 a;200 -;4 right;30 -;4 right;30 -" },
  msgview = { route = ROULETTE, msg = "cycle" },  -- the roulette's Ⓐだよ!! box waits for A: a stable box
  topview = { route = MATCH .. ";200 -", pokes = { { 900, { [0x7E1146] = 0x00 } } }, open_item = true, top = "cycle" },
  battleview = { route = ROULETTE .. ";4 a;150 -;1200 -", start_battle = true, battle_msg = "cycle" },
  cats_all = { route = CATS .. ";4 down;45 -;4 down;45 -;4 down;45 -" },
  options_all = {
    route = OPTIONS
      .. ";4 a;45 -;4 right;45 -;4 b;45 -"                                              -- Cat Lineup: Normal -> Mixed
      .. ";4 down;45 -;4 a;45 -;4 right;45 -;4 right;45 -;4 down;30 -;4 right;45 -;4 down;30 -;4 right;45 -;4 b;45 -" -- COM: Smart, Genius, Off, Off
      .. ";4 right;45 -;4 up;45 -;4 a;45 -;4 right;45 -;4 right;45 -;4 down;30 -;4 right;45 -;4 down;30 -;4 right;45 -;4 b;45 -" -- Rules: Red, Random, Off, Off
      .. ";4 down;45 -;4 a;45 -;4 right;45 -;4 b;45 -"                                 -- Solo: Blue -> Red
      .. ";4 down;45 -"                                                                -- Back to Plaza desc
  },
  win = with(PLAY, { points = WIN }),
  lose = with(PLAY, { points = LOSE }),
  draw = with(PLAY, { points = DRAW }),
  win_next = with(PLAY, { points = WIN, after = "120 -;4 a;300 -" }),        -- つぎもガンバレ + password
  win_special = with(PLAY, { pokes = { NOBATTLE, { AT_STAGE, stage_pokes(8) } }, points = WIN, after = "120 -;4 a;300 -" }), -- スペシャル ステージ! + password
  lose_retry = with(PLAY, { points = LOSE, after = "120 -;4 a;300 -" }),     -- もういっかいチャレンジする?
  lose_quit = with(PLAY, { points = LOSE, after = "120 -;4 a;300 -;4 right;30 -;4 a;300 -" }),
  ending = with(PLAY, { pokes = { NOBATTLE, { AT_STAGE, stage_pokes(9) } }, points = WIN, after = "120 -;4 a;300 -" }),
}
SCENES.credits_end = SCENES.ending
for n = 1, 9 do
  local id = n == 9 and "final" or ("s" .. n)
  SCENES["map_" .. id] = { route = MAP, pokes = { { AT_STAGE, stage_pokes(n) } } }
  SCENES["match_" .. id] = { route = MATCH, pokes = { { AT_STAGE, stage_pokes(n) } } }
end

local scene = SCENE ~= nil and SCENE ~= "" and SCENES[SCENE]
if SCENE ~= nil and SCENE ~= "" and not scene then error("warp.lua: no scene " .. tostring(SCENE)) end
local function queue(route)
  for step in route:gmatch("[^;]+") do
    local n, spec = step:match("^%s*(%d+)%s+(%S+)%s*$")
    if not n then error("warp.lua: bad route step " .. step) end
    L.press(spec, tonumber(n))
  end
end
if scene then queue(scene.route) end
if scene and scene.points then
  -- the set-end routine compares the points here ($00:C5DA LDA $0665; CMP $0666): set them as it reads them
  L.on_exec(0x00C5DA, 0x00C5DA, function()
    poke(0x7E0665, scene.points[1]); poke(0x7E0666, scene.points[2])
  end)
end
-- Message viewer (the string viewer: this game's "strings" are tilemaps). The board's prompt box shows message $85
-- (1-16): $00:E2DD copies 4 rows of 14 tilemap words from $04:ptr (ptr from table $00:9AEF, or $9B0F when $74 bit 9)
-- to the BG3 map shadow $0818 + $52 + row * $40. The viewer does the same copy every frame, so the game's own box
-- shows message n without touching $85 (the game's logic reads it: message 2 starts a battle).
-- msg = n shows message n; msg = "cycle" steps 1..16 (MSG_TABLE=2: the $9B0F table), MSG_EVERY frames each
-- (default 60) from the end of the route, logging "MSG t n frame f"; shoot with --shot-every.
local msg_id = scene and type(scene.msg) == "number" and scene.msg or nil
local logged_text = {}
local function log_text(addr)
  addr = addr & 0x7FFFFF
  if not logged_text[addr] then
    logged_text[addr] = true
    L.log(string.format("TEXT %06X f%d", addr, L.frame))
  end
end
local function draw_msg(id)
  local t = (MSG_TABLE == 2) and 0x009B0F or 0x009AEF
  local ptr = 0x040000 | peek(t + 2 * (id - 1)) | peek(t + 2 * (id - 1) + 1) << 8
  for row = 0, 3 do
    for i = 0, 0x1B do poke(0x7E0818 + 0x52 + row * 0x40 + i, peek(ptr + row * 0x1C + i)) end
  end
  poke(0x7E0075, peek(0x7E0075) | 0x08)  -- $75 bit 3: the NMI ($00:FB0B) DMAs the shadow to VRAM $1800
  log_text(ptr)
end
local msg_at
local top_id, top_at
local bmsg_id, bmsg_at
local ended = false
if scene and scene.play then  -- $00:C5FA STA $0681: the set's result is stored; stop pressing so its screen stays
  L.on_exec(0x00C5FA, 0x00C5FA, function()
    if ended then return end
    ended = true
    L.log("WARP " .. SCENE .. " set ended frame " .. L.frame)
    if scene.after then queue(scene.after) end
  end)
end
if scene and scene.p2 then
  -- mesen-headless has no pad 2 (setInput lands on pad 1 whatever the port): copy JOY1 into the game's pad-2 word
  -- $0633 (pad 1 $0631, read from $4218,x at $00:83E1) as it is written
  L.on_write(0x7E0633, 0x7E0634, function(a) return peek(a == 0x7E0633 and 0x4218 or 0x4219) end)
end
local function poke16(a, v) poke(a, v & 0xFF); poke(a + 1, (v >> 8) & 0xFF) end
local function draw_topbox_pickup(item_idx, p2)
  -- Copy topbox_01 (01:8558) or topbox_02 (01:85D8) into $0818+$52 (4x14 words) and item_name[item_idx-1] into $0818+$60
  local ptr = p2 and 0x0185D8 or 0x018558
  for row = 0, 3 do
    for i = 0, 0x1B do poke(0x7E0818 + 0x52 + row * 0x40 + i, peek(ptr + row * 0x1C + i)) end
  end
  local iptr = 0x018AD8 + (item_idx - 1) * 0x10
  for row = 0, 1 do
    for i = 0, 7 do poke(0x7E0818 + 0x60 + row * 0x40 + i, peek(iptr + row * 8 + i)) end
  end
  -- Clear the description icon at $0BEC/$0C2C and draw the pickup icon at $0B74/$0BB4 ($9B59[item_idx-1])
  local t = peek(0x009B59 + (item_idx - 1) * 2) | (peek(0x009B5A + (item_idx - 1) * 2) << 8)
  poke16(0x7E0BEC, 0x2000); poke16(0x7E0BEE, 0x2000); poke16(0x7E0C2C, 0x2000); poke16(0x7E0C2E, 0x2000)
  poke16(0x7E0B74, t); poke16(0x7E0B76, t + 1); poke16(0x7E0BB4, t + 16); poke16(0x7E0BB6, t + 17)
  poke(0x7E0075, peek(0x7E0075) | 0x08)
  log_text(ptr); log_text(iptr)
end
local function draw_topbox_slot(slot)
  -- Slots 1..7: topbox_01 + item_name 1..7; slot 8: topbox_02 + item_name 1;
  -- slots 9..11: topbox_03..05 (no icon); slots 12..17: topbox_06..11 (item desc 0..5 with icon at $0BEC/$0C2C)
  if slot <= 7 then
    draw_topbox_pickup(slot, false)
  elseif slot == 8 then
    draw_topbox_pickup(1, true)
  else
    local ptr = 0x018658 + (slot - 9) * 0x80
    for row = 0, 3 do
      for i = 0, 0x1B do poke(0x7E0818 + 0x52 + row * 0x40 + i, peek(ptr + row * 0x1C + i)) end
    end
    poke16(0x7E0B74, 0x2000); poke16(0x7E0B76, 0x2000); poke16(0x7E0BB4, 0x2000); poke16(0x7E0BB6, 0x2000)
    if slot >= 12 then
      local k = slot - 12
      local t = peek(0x009B59 + k * 2) | (peek(0x009B5A + k * 2) << 8)
      poke16(0x7E0BEC, t); poke16(0x7E0BEE, t + 1); poke16(0x7E0C2C, t + 16); poke16(0x7E0C2E, t + 17)
    else
      poke16(0x7E0BEC, 0x2000); poke16(0x7E0BEE, 0x2000); poke16(0x7E0C2C, 0x2000); poke16(0x7E0C2E, 0x2000)
    end
    poke(0x7E0075, peek(0x7E0075) | 0x08)
    log_text(ptr)
  end
end
local function draw_battle_bubble(id)
  local ptr = 0x010000 | peek(0x019218 + 2 * (id - 1)) | (peek(0x019219 + 2 * (id - 1)) << 8)
  for row = 0, 3 do
    for i = 0, 0x0F do poke(0x7E0BDE + row * 0x40 + i, peek(ptr + row * 0x10 + i)) end
  end
  poke(0x7E0075, peek(0x7E0075) | 0x08)
  log_text(ptr)
end
local last, k = nil, 0
local item_sent = false
local battle_sent = false
local KEYS = { "a", "x", "a", "y", "a", "b" }  -- A for dialogs and moves; X/Y/B in case a battle comes up
L.on_frame(function(n)
  if scene and scene.start_battle and not battle_sent and n >= 2600 then
    battle_sent = true
    poke(0x7E0087, 0x24)
    poke(0x7E0074, (peek(0x7E0074) & 0x9F) | 0x20)
    poke(0x7E065E, 0x00)
    poke(0x7E0076, peek(0x7E0076) | 0x01)
    L.log("WARP battle poke frame " .. n)
  end
  if scene and scene.open_item and n >= 2100 then
    if not item_sent then
      poke(0x7E066B, 0x3F)
      poke(0x7E066D, 0x3F)
      if (peek(0x7E0076) & 0x20) ~= 0 then
        item_sent = true
        L.log("ITEM_OPEN frame " .. n)
        if scene.after_item then queue(scene.after_item) end
      elseif L.route_done() then
        queue("4 x;20 -")
      end
    elseif scene.top == "cycle" then
      top_at = top_at or n
      local id = (n - top_at) // (MSG_EVERY or 40) + 1
      if id ~= top_id and id <= 17 then top_id = id; L.log("TOP " .. id .. " frame " .. n) end
      if top_id then draw_topbox_slot(top_id) end
    elseif scene.pickup_item then
      draw_topbox_pickup(ITEM_ID or scene.pickup_item)
    end
  end
  if scene and scene.battle_msg == "cycle" and battle_sent and peek(0x7E00AD) == 0x02 and n >= 3120 then
    poke(0x7E00A8, 0x60)  -- hold battle round timer so the speech bubble stays open across all 8 bubbles
    bmsg_at = bmsg_at or n
    local id = (n - bmsg_at) // (MSG_EVERY or 45) + 1
    if id ~= bmsg_id and id <= 8 then bmsg_id = id; L.log("BMSG " .. id .. " frame " .. n) end
    if bmsg_id then draw_battle_bubble(bmsg_id) end
  end
  if scene and scene.msg == "cycle" and L.route_done() then
    msg_at = msg_at or n
    local id = (n - msg_at) // (MSG_EVERY or 60) + 1
    if id ~= msg_id and id <= 16 then msg_id = id; L.log("MSG " .. (MSG_TABLE or 1) .. " " .. id .. " frame " .. n) end
  end
  if msg_id and L.route_done() then draw_msg(msg_id) end
  if scene and scene.play and not ended then
    if n == AT_END then
      for a, v in pairs(END) do poke(a, v) end
      L.log("WARP " .. SCENE .. " end set frame " .. n)
    end
    if L.route_done() then
      k = k % #KEYS + 1
      queue("4 " .. KEYS[k] .. ";12 -")
    end
  end
  for _, p in ipairs(scene and scene.pokes or {}) do
    if n == p[1] then
      for a, v in pairs(p[2]) do poke(a, v) end
      L.log("WARP " .. SCENE .. " poke frame " .. n)
    end
  end
  if SCENE_FLAG then
    local v = peek(SCENE_FLAG)
    if SCENE_FLAG == 0x7E00AD then
      if v == 0x21 then v = 0x0A elseif v == 0x22 then v = 0x0D elseif v == 0x23 then v = 0x0C end
    end
    local ok = v == SCENE_VAL
    if ok ~= last then
      L.log((ok and "SCENE_OK " or "SCENE_FAIL ") .. (SCENE or "-") .. " frame " .. n)
      last = ok
    end
  end
end)
