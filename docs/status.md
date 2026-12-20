# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate (phase 5 engine spike and marker build passed 2026-12-21). Last builds:
  - Identity: `build/asameshimae_en.sfc`, sha1 `da6ac0d2c305c6c6fb8ab281560d2cf65648f048` (identical to dump).
  - Marker (2 MiB): `build/asameshimae_marker.sfc`, sha1 `1b5f88130f04ac1bfb4d64e5d99b8ba38f3ed589` (smoke ok, 163 audited writes, `romdiff.py` 0 unexpected diffs).
- **Done:** Phase 0 setup. Phase 1 recon (no text encoding: all text is tiles; LZ `tools/lz.py`; blocks
  `docs/re/blocks.tsv`; graphics survey G1-G24 `docs/re/graphics.md`; 2 MiB LoROM expansion verified). Phase 2 debug
  tool: `tools/debug/warp.lua` + `tools/debug/scenes.tsv`, 52 scenes from a cold boot (added `options_com_desc`,
  `options_com`, `options_rules_desc`, `options_rules`, `options_solo`, `item_use`, `item_pickup` in phase 5). Phase 3
  identity build (`tests/test_identity.py`). Phase 4 extract (`tools/extract.py`, `script/*.json`, 129 entries / 119
  text, exact roundtrip). Phase 5 engine spike and marker build:
  - Open-licence MIT pixel fonts (`tools/fonts.py`: 95-glyph printable ASCII `FONT_8X8`, `FONT_8X16`, and narrow `FONT_TINY`, documented in `docs/fonts.md`).
  - Static engine patch (`asm/patch.asm`, Asar 1.91): expands ROM to 2 MiB (`$7FD7=$0B`), relocates `0F:BD24..C236` OAM lists & `tile_str_opt` to bank `$20`, adds proportional X advance `tile_str_adv` at `$00:B769` + `$20:8000`, switches Options `nb=0` OAM (`$00:B773`) to 8x8 sprite pairs for 8x16 proportional letters, adjusts COM/Rules edit column spacing (`$2C`/`$24`), and relocates edited LZ blocks `053583` (`$21:8000`) and `06BA4E` (`$22:8000`).
  - Inserter (`tools/insert.py`) + `build.py --marker`: installs fonts into BG3 (`0FC000`/`0FF400`/`0F0000`), map (`06BA4E+$5400`), and Options OBJ (`053583+$7000/$9000`), packs Plaza/Cats 16x16 OAM strips, renders `item_name`/`oam_cat_breed` (`FONT_TINY`), `battle_menu` (56x40 packed 5-row canvas), `hud_side`, `hud_mode`, `quit_box`, `result_banner`, and `stage_plate`.
  - Cold-boot marker tour + glyph torture tests (all 95 printable ASCII + double spaces verified in-game on BG3 `torture_bg3.png` and Options `options.png`/`options_return.png`); all 32 box groups measured in-game with proof shots in `work/qa/shots/` -> `docs/boxes.tsv`, `tools/export_boxes.py`, `boxes.py` 0 problems; `tools/batches.py` ADAPTER calibrated with exact measured pixel/tile/line limits; `tests/test_engine.py` passes.
- **Next:** Phase 6 translate: populate `glossary.md` (with D1-D5 rulings), split untranslated entries with `tools/batches.py split`, translate script batches, run independent reviewer pass (via `agy` / `review_agent.py`), story pass, and redraw all G1-G24 graphics-text rows in `script/graphics_text.json` (except kept-Japanese title logo if no official English exists, per D5).
- **Open gaps (debug tool):** `01BA00`/`02BA00`/`033A00` are battle blocks for other cats (`$00:8D6E`); `020000`/`021D46` are unreferenced copies of `0FB200`/`0FE800`. Item pickup/use gap closed (`item_use`, `item_pickup` scenes added).
- **Open bugs:** none.
- **Waiting on the user:** nothing. Note (non-blocking): the harness review agent `antigravity:gemini-4-neon-high` is
  not supported by the skill's `review_agent.py` (claude/codex/opencode only); the `agy` CLI is installed. A wrapper
  for `agy -p` is needed before phase-6+ independent reviews.
