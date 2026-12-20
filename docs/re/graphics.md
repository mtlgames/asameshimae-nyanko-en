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
| G2 | Title: prompt | スタートボタンをおしてね!! | BG/OBJ | raw near the logo (`048000` bank, sheet 00028 rows 46-48) - guess | tour |
| G3 | Plaza sign: title | ひろば | OBJ | block `053583` +0 (sheet 00151 rows 24-27) | tour + sweep |
| G4 | Plaza sign: menu 1 | ひとりであさにゃん / ふたりであさにゃん / いろいろかえてみる | OBJ | block `053583` +0 (00151 rows 32-39) | tour + sweep |
| G5 | Plaza sign: menu 2 | ゲームをはじめる / パスワード | OBJ | block `053583` +0 | tour + sweep |
| G6 | Cat select | どのねこであそぶ? + breed names アメショー, ペルシャ, アビスケ (and the others) | OBJ | block `053583` +0 (00151 rows 24-31) | tour + sweep |
| G7 | Options: heading | いろいろえらんでネ!! | BG1 | block `053583` (BG chr at `+$5000`) | tour |
| G8 | Options: buttons | ねこのならび, ルール, コンピューター, ひとりであそぶ, ひろばにもどる | BG1 | block `053583` | tour |
| G9 | Options: descriptions | さいしょにいるねこの ならびかたをきめます, ふつう, ひろばにもどります, ... (OBJ glyph set) | OBJ | glyphs block `053583` +`$7000`; OAM lists `07BE80` (table) | tour + sweep (00154/00155) |
| G10 | Island map: banner | ブレックファウス島 | BG | block `06BA4E` (00172 row 37) | tour + sweep |
| G11 | Island map: stage plate | ステージ 1-5, スペシャル 6-8 | BG | block `06BA4E` (00173 rows 82-84) | tour + sweep |
| G12 | Island map: stage names | やねのうえ, こうえん, いけ, ... (grey kana set, composed) | BG | block `06BA4E` (00173 rows 85-95) | tour + sweep |
| G13 | Match: first-move box | せんこうは / あかネコ, あおネコ | BG3 2bpp | raw ROM bank `F8000` (00095 rows 78-90) and block `020000` (00116) | tour + sweep |
| G14 | Match: prompt box | Ⓐできめて!, Ⓐきめた!, パス..., マークにおけるよ, いま(cat)はの ふいネコ ばんだよ! etc. | BG3 2bpp | raw ROM `F8000` (00095 rows 80-86), `F0000` (00092 rows 0-9: ねこパンチ, ねこキック, バトルしあう?, ねこっとび, のしょうり, ひきわけ! もういっかい) | tour + sweep |
| G15 | Match: HUD | セット, あか/あお, TIME, POINT | BG3 | raw `F8000` (00095 rows 9-13, 75-77), block `020000` | tour + sweep |
| G16 | Match: items | ITEM, アイテム, てにいれた..., そこには マタタビ..., スーパーボール..., ふぉっと~ん | BG3 2bpp | raw `F8000` (00095 rows 87-117), block `021D46` (00119) | sweep |
| G17 | Match: result | (cat)のかち, ひきわけ | BG3 2bpp | raw `F8000` (00095 rows 97-103), block `021D46` (00119 rows 1-7) | sweep |
| G18 | Pause | ゲームをやめる? はい いいえ, PAUSE | BG3 2bpp | raw `F8000` (00095 rows 104-110), block `021D46` | sweep |
| G19 | Cat sprite prop | 外出中 sign (plus two small kanji signs) | OBJ | raw ROM `80000`, `88000`, `90000`, `98000` (one copy per cat set; 00049 rows 12-14, 52-55) | sweep + tour (m1 OBJ) |
| G20 | Password / big kana set | パスワード box + large hand-drawn kana/kanji glyph set | OBJ? | block `063B33` (00163 rows 18-19, 31-43) | sweep only |
| G21 | Unknown big kana | もついらかご, アジするや (outlined kana pieces) | ? | block `063B33` (00163 rows 8-16) | sweep only |
| G22 | Latin font | A-Z 0-9 !?&%©., (credits/copyright?) | BG 2bpp | raw ROM `10000` (00008 rows 32-39) | sweep only |
| G23 | Copyright lines | © A.P.S. J-FORCE, © ZAMUSE 1994 | BG3 | raw `38000` area (00022/00023) | tour |
| G24 | Logos | ZAMUSE, J-FORCE | BG | block `00B954` (00100), raw `E8000` (00088) | tour |

Phase 2 (`tools/debug/scenes.tsv`, proof shots `work/states/<scene>.png`) reaches every screen named here: results
(G17: banner のかち / ひきわけ; つぎもガンバレ + password and もういっかいチャレンジする? = block `063B33`, so G20/G21
are these screens), two-player mode, password entry, stages 1-8 and the final stage, pause (G18: PAUSE; ゲームをやめる?
はい いいえ on Select), ending and credits (credits are already romaji/English; the end screen shows © lines only).
Every G14/G16 prompt-box message (incl. アイテムを もってないヨ, アイテムは つかえないヨ) shows through the `msgview`
scene (`docs/re/ram.md`). Still unseen on screen: the item pick-up texts of G16 (てにいれた, マタタビ, スーパーボール,
ふぉっと~ん) and the screens of blocks `01BA00`, `020000`, `021D46`, `028BCC`, `02BA00`, `033A00` (never loaded by
any scene so far).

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
