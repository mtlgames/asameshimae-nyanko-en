# RAM map and game flow (phase 2)

Found by disassembly (`dis65816.py`) and RAM dumps (`probes/ramdump.lua`); every value below is used by
`tools/debug/warp.lua`, and each scene it reaches is proven by `scene_states.py regen` (shots in `work/states/`).

## Flow

No savegame (no SRAM); progress is a 4-symbol password. The code is nested calls with per-frame waits (`JSL $00:824C`),
not one scene id. Top-level per-frame dispatcher `$00:C2F4` on `$76` bits: `$80` ending (`$BE3D`), `$01` `$9BE5`,
`$02` menus/map (`$A864`), `$40` set result (`$BCFD`), `$08` match start (`$C333`), else board play.

Title -> plaza sign (ひとりで / ふたりで / いろいろかえてみる) -> ゲームをはじめる (clears `$1143`) or パスワード ->
cat select -> island map (stage plate) -> match: intro, first-move roulette, board play with battles
(X ねこパンチ, Y ねこキック, B ねこっとび) -> set result banner -> 1P: win screen つぎもガンバレ + password, or
もういっかいチャレンジする? (retry / quit to plaza); 2P: back to the title. Winning the final stage -> ending, credits.

## Variables (verified unless marked)

| Addr | Meaning | Evidence |
|---|---|---|
| `$1141` | current stage, one bit: bit0 stage 1 .. bit7 stage 8, `0` = final stage | `$00:B036` -> table `$9A98` -> `$0683`; poke shows other boards (match_s1..final) |
| `$1143` | cleared stages mask; `$FF` unlocks the final stage | `$00:95D9` ORs `$1141` in after a win; map marks (`$9448`) |
| `$1145`, `$1146` | options (COM level / music / anim; rule bits) | options editor `$00:B8AE-$B960`; `$1146` bit0 = バトル is a guess |
| `$1147` | players: 1 or 2 | set by the plaza menu; `$8413` input routing |
| `$0665` / `$0666` | points left / right (the game recounts them from the board) | HUD; `$00:C5DA` compares them at set end |
| `$0667` / `$0668` | cats left, left / right; `$0667 = 0` ends the set at the next check (`$00:C4BF`) | poke test |
| `$0681` | set winner: 1 left, 2 right, 0 draw | `$00:C5FA` |
| `$0683` | stage block bank (`$07`-`$0F`), LZ source of the board graphics | `$00:8983` -> `JSL $86F8` |
| `$74`, `$75`, `$76`, `$77` | menu / sub-state bits, top state, pause (`$77` `$80` pause, `$40` quit prompt) | dumps per scene |
| `$85` | prompt-box message id (1-16); `$87` its timer (also fades, ending scroll: `$E0` = last screen) | `$00:E279` |
| `$AD` | bank of the last LZ block read (`$01` title, `$0A` plaza/options, `$0D` map, `$0C` results, `$02` battle) | LZ pointer `$AB` |
| `$0631` / `$0633` | pad 1 / pad 2 held (16-bit, from `$4218,x` at `$00:83E1`); `$0641` the current side's | disasm |

## Prompt-box messages (the string viewer)

`$00:E2DD`: message `$85` -> pointer from `$00:9AEF + 2*(id-1)` (16 entries; `$9B0F` when `$74` bit 9, the same
texts with the other side's cat colour) into bank `$04`; 4 rows of 14 tilemap words are copied to the BG3 map shadow
`$0818 + $52 + row*$40`, DMA'd to VRAM `$1800` by the NMI (`$00:FB0B`) when `$75` bit 3 is set. `warp.lua` scene
`msgview` does the same copy for ids 1..16 (`MSG_TABLE=2` for `$9B0F`), so every message shows in the game's own
box. A second box routine `$00:E326` (bank `$01`, the top box: せんこうは etc.) is not in the viewer yet.

## Emulator note

mesen-headless has no second pad (`emu.setInput(x, 1)` lands on pad 1). Two-player scenes copy JOY1 into the game's
pad-2 word `$0633` with a write hook.
