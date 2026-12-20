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
- Pointer table `0F:BE80` (file `07BE80`), 8 little-endian 16-bit pointers into bank `$0F`, one per option row
  (rows 3, 6, 7 share an empty list at `BEE1`).
- Glyphs are 16x16 sprites: tile `t` covers `t, t+1, t+16, t+17`. A list is one or two lines (y `$90`/`$A0`), 16 px
  per kana. Tiles come from the screen's glyph set, uploaded once with the whole screen (block `053583`
  `+$7000 -> VRAM $C000`), not per string.

| Ptr | File | Records | Text (tour) |
|---|---|---|---|
| `BF78` | `07BF78` | 24 | (ねこのならび: two lines) |
| `C063` | `07C063` | 18 | (ルール) |
| `C0AC` | `07C0AC` | 9 | ひろばにもどります |
| `BF43` | `07BF43` | 13 | (level / setting values) |
| `BFD9` | `07BFD9` | 15 | (computer level) |
| `BEE1` | `07BEE1` | 0 | (empty) |

The first description, さいしょにいるねこの / ならびかたをきめます, lives at `07BE90` (bytes before `BEE1`); which table
entry or code path points there is open (it may be the default shown on entry). Row texts are tour readings,
to be confirmed per id in phase 4.

## Implication for the translation

English needs more letters than kana. Plan for phase 5: replace each screen's 16x16 glyph set with 8x16 (or
proportional, pre-rendered) English letters and rewrite the OAM lists, or render each description as pre-drawn
sprite strips. Both are graphics + data edits; there is no script to insert.
