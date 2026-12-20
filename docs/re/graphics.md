# Graphics-text survey (phase 1)

The game has **no text engine and no font renderer**: every Japanese word on screen is tile graphics. Three forms:

1. **Pre-drawn labels on a BG layer** (menu signs, banners, match messages): whole words drawn in tiles, placed by a
   tilemap. Most live in LZ blocks (`docs/re/blocks.tsv`, `tools/unpack.py`), some raw in ROM.
2. **Per-screen OBJ glyph sets + OAM record lists**: a screen's block holds only the 16x16 kana it needs (deduplicated);
   each sentence is a list of 4-byte OAM records (x, y, tile, attr) ending `FF`. See `docs/re/text.md`.
3. **Small per-screen kana sets on BG** (stage names on the island map): deduplicated glyphs, composed by tilemap.

Sources: tour (boot route, plaza, options, cat select, island map, match; `work/qa/r1`, `r2`, `opt`, `m1`) and the
static sweep `tiles.py sweep ROM work/blocks --fmt snes4,snes2,gba4 --zoom 2` (183 sheets, read by 6 read-only reviewer
subagents; readings below are theirs unless marked *tour*). Sheet numbers refer to `work/sweep/index.tsv`.

## Survey

| # | Screen / element | Japanese | Layer | Source (file offset) | Seen |
|---|---|---|---|---|---|
| G1 | Title: logo | あさめしまえにゃんこ (stylised logo) | BG | raw ROM after block `048000`, about `04CD71` (DMA `09CD71`); sheet 00028/00029 | tour + sweep |
| G2 | Title: prompt | スタートボタンをおして!! | BG | raw near the logo (`04F000` area in bank 09) | tour + bg1 render |
| G3 | Plaza sign: title | ひろば | OBJ | block `053583` +0; OAM `0F:BD24` | tour + sweep |
| G4 | Plaza sign: menu 1 | ひとりであさにゃん / ふたりであさにゃん / いろいろかえてみる + BG2 fence graffiti `デスにゃんこ` | OBJ / BG2 | OAM `0F:BD4D`; graffiti in block `053583` `+2800` | tour + sweep |
| G5 | Plaza sign: menu 2 | ゲームをはじめる / パスワード | OBJ | block `053583` +0; OAM `0F:BDAE` | tour + sweep |
| G6 | Cat select | どのねこであそぶ? + breed names アメショー, アビ, ミケ, ペルシャ | OBJ | block `053583` +0; OAM `0F:BDE3`, `0F:BE14` | tour + sweep |
| G7 | Options: heading | いろいろえらんでネ!! | BG1 | block `053583` (BG chr at `+$5000`) | tour |
| G8 | Options: buttons | ねこのならび, ルール, コンピューター, ひとりであそぶ, ひろばにもどる | BG1 | block `053583` | tour |
| G9 | Options: descriptions | さいしょにいるねこの ならびかたをきめます, ふつう, ひろばにもどります, ... (OBJ glyph set) | OBJ | glyphs block `053583` +`$7000`; OAM lists `07BE80` (table) | tour + sweep (00154/00155) |
| G10 | Island map: banner | ブレックファウス島 | BG | block `06BA4E` (00172 row 37) | tour + sweep |
| G11 | Island map: stage plate | ステージ 1-5, スペシャル 6-8 | BG | block `06BA4E` (00173 rows 82-84) | tour + sweep |
| G12 | Island map: stage names | やねのうえ, こうえん, いけ, ... (grey kana set, composed) | BG | block `06BA4E` (00173 rows 85-95) | tour + sweep |
| G13 | Match: first-move box | せんこうは / あかネコ, あおネコ | BG3 2bpp | raw ROM bank `F8000` (00095 rows 78-90) and block `020000` (00116) | tour + sweep |
| G14 | Match: prompt & battle | Ⓐできめて!, マークによべるよ, そこはよべないヨ, ねこパンチ, ねこキック, ねこっとび, せーの!!, のしょうり!, ひきわけ! もういっかい etc. | BG3 2bpp | tilemaps `04:B200`, `01:8358`, `04:A7B0`; tiles `0FC000`, `0F0000` | tour + Phase 4 extract |
| G15 | Match: HUD | セット, バトル, あおネコ/あかネコ, TIME, POINT | BG3 | tilemaps `04:BC92`, `01:8318`, `04:BCD2`; tiles `0FC000` | tour + Phase 4 extract |
| G16 | Match: items | ITEM, てにいれた!, どのネコにつかう?, そこには/いまは つかえないヨ!, かつおぶし, スーパーボール, ふわふわマット, さかなのほね, ネコかん, マタタビ, スズつきくびわ + 6 descriptions | BG3 2bpp | tilemaps `01:8558..8B47`; tiles `0FF400..0FF9FF` (overlaid at VRAM `$B200` when `$76` bit 5 set) | Phase 4 extract |
| G17 | Match: result | (cat)のかち, ひきわけ | BG3 2bpp | raw `F8000` (00095 rows 97-103), block `021D46` (00119 rows 1-7) | sweep |
| G18 | Pause | ゲームをやめる? はい いいえ, PAUSE | BG3 2bpp | raw `F8000` (00095 rows 104-110), block `021D46` | sweep |
| G19 | Cat sprite prop | 外出中 sign (plus two small kanji signs) | OBJ | raw ROM `80000`, `88000`, `90000`, `98000` (one copy per cat set; 00049 rows 12-14, 52-55) | sweep + tour (m1 OBJ) |
| G20 | Password / big kana set | パスワード box + large hand-drawn kana/kanji glyph set | OBJ? | block `063B33` (00163 rows 18-19, 31-43) | sweep only |
| G21 | Unknown big kana | もついらかご, アジするや (outlined kana pieces) | ? | block `063B33` (00163 rows 8-16) | sweep only |
| G22 | Latin font | A-Z 0-9 !?&%©., (credits/copyright?) | BG 2bpp | raw ROM `10000` (00008 rows 32-39) | sweep only |
| G23 | Copyright lines | © A.P.S. J-FORCE, © ZAMUSE 1994 | BG3 | raw `38000` area (00022/00023) | tour |
| G24 | Logos | ZAMUSE, J-FORCE | BG | block `00B954` (00100), raw `E8000` (00088) | tour |

Phase 4 (`tools/extract.py` + `tests/test_extract.py`) verified every tilemap, OAM list, tile-string, and stage plate
from rendered VRAM previews and disassembly:
- `01:8558..8B47` (G16 item pickup prompts, descriptions, and 7 item names) uses `0FF400..0FF9FF` (`$7E:8E00`)
  DMA'd to VRAM `$B200` by NMI `$00:F8DE` when `$76` bit 5 is set.
- `01BA00`, `02BA00`, `033A00` are battle screen LZ blocks loaded by `$00:8D6E` (`$0689:BA00` from bank `$01/$02/$03`).
- `020000` and `021D46` are unreferenced copies of `0FB200..0FE7FF` (differing by 18 bytes at `+1C3..1FF`) and
  `0FE800..0FFBFF` (exact match), respectively. `028BCC` is an unreferenced degenerate LZ stream.

## Gaps in this survey

- Sweep readings are by eye from 2x sheets in a guessed format; small kana readings are low confidence. Exact strings
  get recorded per screen in phase 4 (extract), from tile/OAM data, not from these readings.
- Stage blocks (`058000`, `060000`, `070000`, `078000`, `040000`, `048000`, `050000`, `068000`, `038000`, all `$8200`)
  hold board graphics plus tilemaps (the striped regions at sheet rows ~41-52 render as tilemap words in 2bpp/1bpp
  too) - guess, no Japanese seen there.
- Raw ROM sources were only seen as DMA sources (`docs/re/compression.md`); OBJ tiles in 1D sprite order (16x16
  sprites) can hide words from a sweep. Glyph sets were found anyway (G9, G12, G20).
- Block `020000`/`021D46` and raw `F8000` hold the same match texts. **verified** for the one-player match (stage 1):
  BG3 chr `VRAM $A000-$BFFF` = raw ROM `0FC000-0FDFFF` (`vramfind.py` on `work/qa/m1`, all 512 tiles found, none in
  the blocks). What loads blocks `020000`/`021D46` (two-player mode? unused?) is open: check with `lzlog.lua` in
  phase 2.

## Redraws (phase 6)

Text drawn by the inserter from `script/*.json` (no redraw needed): G3, G4 menu, G5, G6, G9, G11, G12, G14, G15 HUD
side/mode, G16, G17, G18. Redrawn as images by `tools/gfx.py` from `gfx/rows.tsv` (English from
`script/graphics_text.json`, output `gfx/out/<id>.png`, original crop `gfx/orig/<id>.png`, both gitignored since
they hold original art): G2 `gfx_02`, G4 graffiti `gfx_03`, G7 `gfx_04`, G8 `gfx_05`-`gfx_09`, G10 `gfx_10`, G13
`gfx_11`, G15 labels `gfx_12`/`gfx_13` (BG2 tiles `1D4..`/`1ED..`, not BG3), G19 `gfx_17` (OBJ sheet `081400`, four
copies) plus its two tumbling frames in sheet rows 52-55 (`086800`, cols 0-7, byte-identical in all four copies):
`gfx_17b` turned a quarter left (x 8-31), `gfx_17c` small and upside down (x 40-55, 5 px `squat` font), G20/G21
`gfx_18`, `gfx_18b` (`block:063B33+8000`, Special Stage unlock when `$1143=$FF`), `gfx_19`-`gfx_22`. Full-clear
headings (`gfx_18`, `gfx_18b`, `gfx_20`) render in uniform palette 5 (cyan ink 15, lavender shadow 14); Phase 7 must
write palette 5 onto their rewritten BG1 tilemap cells in `063B33`. A row's `@X,Y,W,H` box (`tools/gfx.py`) limits erase and lettering to the text inside the
tile-aligned rect, so bevels, sign edges and plank grooves stay; `tests/test_gfx.py` floods each row's lettering
indices from its box on the original (pad 8) and fails if a stroke leaves the box or the redraw changes a pixel
outside it. Kept Japanese: G1 title logo (D5, `script/keep_jp.txt`). Already Latin: G22-G24
(`gfx_14`-`gfx_16`, `gfx_23`-`gfx_25`). `tests/test_gfx.py` fails if a Japanese row has neither.

The PPU dumps `gfx/rows.tsv` reads (`work/gfxsrc/<scene>`) come from the original ROM and the phase-2 states:
`emu.py "rom/Asameshimae Nyanko (Japan).sfc" --out work/gfxsrc/<scene> --state-in work/states/<scene>.mss --frames 4
--script <skill>/scripts/lua/probes/ppudump.lua` for title, plaza, options, map_s1, roulette, match_s1, win_next,
win_special, lose_retry. `tools/gfxsrc.py DUMP LAYER X Y W H --grid` prints the tile/palette grid under a rect.

Phase 7 (`tools/gfx_import.py`, called by `tools/insert.py` during `build.py`) re-imports all 21 rows directly from
the original ROM and decompressed LZ blocks (`053583` -> `$21:8000`, `06BA4E` -> `$22:8000`, `063B33` -> `$23:8000`,
relocated at `$00:9521`), with no build-time dependency on `work/gfxsrc/`; `tests/test_phase7.py` checks bit-for-bit
equivalence against `tools/gfx.py` and enforces `docs/re/allowed_ranges.txt` via `tools/romdiff.py`.
