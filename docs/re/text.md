# Text (phase 1)

## No character encoding

**verified** (negative): relative search (`relsearch.py`, every kana order, 1- and 2-byte, LE/BE) finds none of
ゲームをはじめる, いろいろかえてみる, ひとりであさにゃん, ブレックファウス, スタートボタンをおしてね, やねのうえ, せんこうは,
いるねこの, さいしょにいる, をきめます (the one hit for おしてね, `0695E9`, is a lookup table, not text). No Shift-JIS or
EUC-JP copy of them either. Every on-screen string traced so far is tiles (`docs/re/graphics.md`). The Shift-JIS in
WRAM (`$1119`: 「今夜は帰さないよ」 by 怪人21面相) is a leftover in uninitialised RAM, not game text.

So there is no `.tbl`: "text" is (a) pre-drawn tiles placed by tilemaps and (b) OAM record lists over a per-screen
glyph set. Phase 4 extracts both as data, keyed by screen.

## OAM record lists (options descriptions)

**verified** (sprite tile bytes traced: `watch.lua` on the OAM shadow tile byte `$0223` -> writer `$00:B789`, which
copies from `[$89]`; `snes_romreads` shows it reading `0FC0AC`; the bytes there match OAM after the cursor move,
`work/qa/optq`).

- Writer `$00:B77F`: `LDA [$89],y; CMP #$FF; BEQ done; STA $0211,x` (OAM shadow `$0211`, DMA'd each frame by
  `$00:F630`). Records are 4 bytes: x, y, tile, attr (`30`/`31`: priority 3, palette 0, name bit). `FF` ends a list.
- Pointer tables `0F:BE7C` (5 pointers, `$79 = 1..5`: options descriptions) and `0F:BE86` (5 pointers: 8x8 preview subheaders, `BEE1` empty when none), read by `$00:B328` / `$00:B33C` (file `07BE7C`). `0F:BE14` (4 pointers): cat breed OAM lists (`アメショー`, `アビ`, `ミケ`, `ペルシャ`). `0F:C1D9` (19 pointers): 8x8 tile-string lists (`0F:C1FF..C236`, option values).
- Glyphs are 16x16 sprites: tile `t` covers `t, t+1, t+16, t+17` (8x8 subheaders use `attr = $31` -> name bit 1, VRAM `$E000`). A list is one or two lines (y `$90`/`$A0`), 16 px per kana. Tiles come from the screen's glyph set, uploaded once with the whole screen (block `053583` `+$7000 -> VRAM $C000`), not per string.

| Ptr | File | Records | Text (verified Phase 4) |
|---|---|---|---|
| `BE90` | `07BE90` | 20 | `さいしょにいるねこの / ならびかたをきめます` (`0F:BE7C[0]`) |
| `BEE2` | `07BEE2` | 24 | `COMレベル、おんがく、 / アニメのへんこうをします` (`0F:BE7C[1]`) |
| `BF78` | `07BF78` | 24 | `バトル、あそびにいく、ねる / などのせっていをします` (`0F:BE7C[2]`) |
| `C063` | `07C063` | 18 | `ひとりであそぶときの / せっていをします` (`0F:BE7C[3]`) |
| `C0AC` | `07C0AC` | 9 | `ひろばにもどります` (`0F:BE7C[4]`) |
| `C016` | `07C016` | 19 | `ゲームでつかうねこの / しゅるいをきめます` (unreferenced/unused) |
| `BF43` | `07BF43` | 13 | `レベル / おんがく / バトルアニメ` (8x8, `0F:BE86[1]`) |
| `BFD9` | `07BFD9` | 15 | `さきにプレイ / バトル / あそび・ねる` (8x8, `0F:BE86[2]`) |
| `BEE1` | `07BEE1` | 0 | (empty) |

## Extracted script pools (Phase 4, verified by `tools/extract.py` + `tests/test_extract.py`)

All tile-drawn text pools, OAM lists, tile-strings, and stage plates are extracted to `script/*.json` with exact
byte-for-byte roundtrip (`encode(decode(bytes)) == bytes`):
- `script/prompt_box.json`: `04:B200..BA7F` (17 x 14x4 prompt-box tilemaps, `00:9AEF`/`00:9B0F`).
- `script/top_box.json`: `01:8558..8B47` (11 x 14x4 top-box / item pickup + descriptions via `00:9B2F`/`9B37`/`9B3F`, plus 7 x 4x2 item pickup names via `00:9B4B`; uses `0FC000` with `0FF400..0FF9FF` overlaid at VRAM `$B200` when `$76` bit 5 is set).
- `script/match_ui.json`: `01:8000..8557` (result banners, `あおネコ`/`あかネコ` HUD sides, 8 battle speech bubbles via `01:9218`), `03:A000..A431` (`PAUSE`, `ゲームをやめる? はい いいえ`, unpause restore), `04:A7B0..A96F` (battle `X/Y/B` command menu), `04:BA80..BEF1` (stage anims + `セット/バトル` HUD mode + TIME clock).
- `script/stage_plates.json`: LZ block `06BA4E` `+7400..790F` (9 x 12x6 stage plates, pointers at `03:A420`).
- `script/oam_lists.json`: `0F:BD24..C236` (18 OAM lists + 19-ptr table `0F:C1D9` + 13 8x8 option-value tile-strings).
- `script/graphics_text.json`: G1-G24 pre-drawn BG/OBJ graphics text + plaza fence graffiti (`デスにゃんこ`).

## Implication for the translation

English needs more letters than kana. Plan for phase 5: replace each screen's 16x16 glyph set with 8x16 (or
proportional, pre-rendered) English letters and rewrite the OAM lists, or render each description as pre-drawn
sprite strips. Both are graphics + data edits; there is no script to insert.
