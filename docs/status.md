# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 7. Insert, fit, check (phase 6 translate passed 2026-12-21). Last builds:
  - English: `build/asameshimae_en.sfc`, sha1 `a179cdfbde8bc60edf94090ec14203243779559b` (smoke ok; all script text inserted; graphics redraws not yet imported).
  - Marker (2 MiB): `build/asameshimae_marker.sfc` (rebuilt with the phase-6 engine changes; `boxes.py` 0 problems).
- **Done:** Phase 0 setup. Phase 1 recon (no text encoding: all text is tiles; LZ `tools/lz.py`; graphics survey
  G1-G24 `docs/re/graphics.md`). Phase 2 debug tool (`tools/debug/warp.lua`, 52 scenes). Phase 3 identity build.
  Phase 4 extract (`script/*.json`, 129 entries). Phase 5 engine spike + marker build (fonts `tools/fonts.py`, Asar
  patch `asm/patch.asm`, inserter `tools/insert.py`, width gate `docs/boxes.tsv`). Phase 6 translate:
  - `glossary.md` filled (D1-D5 rulings, places, items, moves, terms); briefs `docs/translator-brief.md`,
    `docs/reviewer-brief.md`, `docs/story-reviewer-brief.md`; `docs/synopsis.md` (2 screen "chapters").
  - b001 (all 111 untranslated entries) translated by a translator agent, merged; independent review by
    `antigravity:gemini-4-neon-high` through `tools/review_agy.py` (wrapper for `agy -p`; the skill's
    review_agent.py has no antigravity backend): 3 Critical (icon placeholders out of place) + 4 Important fixed
    (`work/review/b001.fix.tsv`), and `batches.py check` now enforces icon/`{item}` placement. Story pass: both
    chapters `ok` (`work/qa/story/verdicts/`); Minors fixed or waived in `docs/polish.md` (all ticked).
  - Engine work instead of abbreviating (D4): battle menu widened one column (`_widen_battle_menu_tilemap`, limit
    62 px, "Cat Punch"); HUD Set/Battle plates in a tall tiny font, small dim plate widened 16 -> 32 px with new cap
    tiles `$1BC-$1BF` (patched in both the hud_mode tilemaps and the first BG3 screen map `0FE000`); stage plates
    share one tile pool (`$03-$BF`), a header over 10 chars ("Special Stage") drawn in the tiny font; "Random"
    allowed 44 px (last column). Verified by cold-boot warps: HUD, map_final plate.
  - Graphics redraws: `tools/gfx.py` + `gfx/rows.tsv` render all 20 Japanese graphics rows in English
    (`gfx/out/<id>.png`, gitignored with `gfx/orig/`; sources are PPU dumps in `work/gfxsrc/`, recipe in
    `docs/re/graphics.md` §Redraws). Title logo kept Japanese (D5, `script/keep_jp.txt`). `tests/test_gfx.py`.
  - Phase-6 review fixes (2026-12-21, `H:\translation\.harness\reviews\asameshimae-nyanko-en-phase6.md`): map banner
    rect widened over 島; lose-screen buttons 88 px, erase only the ink (bevels kept); password heading rect from
    y=88 with an `@` text box (`!!` tops gone, sign notches kept); HUD Blue/Red redrawn white with blue/pink
    outlines, row-wise inpaint (`eh`), Blue's rect 24 px tall with a box (its y=168 shadow); out sign's two tumbling
    frames added (`gfx_17b`/`gfx_17c`, 20 rows now); `tests/test_gfx.py` floods each row's lettering from its box
    (rectcover-style coverage + no change outside the box). まだら is the Cat Lineup formation: Spotty -> Mixed,
    glossary fixed, chapter 1 story pass re-run (1 Important: Cat Lineup description -> "Set how the cats / line up at
    the start."; solo description made imperative; re-review `ok`, Minors waived in `docs/polish.md`). Unused `_GFX_PX_LIMITS` removed (gfx limit = the rows.tsv rect).
    Not fixed (Minor): `First Move:` in the tall tiny font reads thin; battle-menu proof shot still marker-era.
- **Next:** Phase 7 insert, fit, check: import the 20 redraws through the build (an `@` box row imports its whole rect) (`tools/gfxsrc.py DUMP L X Y W H
  --grid` gives each rect's tiles; tiles shared with other cells, e.g. options BG tile `$001`, map banner repeats,
  need new tiles + tilemap edits in the LZ blocks `053583`, `06BA4E`, `063B33`; title prompt tiles `$B3-$D2` in raw
  bank 09 are unique; out sign = OBJ sheet `081400` (tumbling frames `086800`) in four copies `080000/088000/090000/098000`; HUD labels on BG2
  tiles `$1D4..`/`$1ED..`); then romdiff/control-code checks as the one-command check.
- **Open gaps (debug tool):** the `battle` warp (mashes A through real play) misses on the English build: RNG timing
  shifted with the rebuilt LZ blocks (`work/regen_en.log`, 51/52 ok). Make it poke the battle start before phase 8.
  `01BA00`/`02BA00`/`033A00` battle blocks for other cats; `020000`/`021D46` unreferenced copies. The battle-menu
  proof shot `work/qa/shots/battle.png` is still the marker-era one (needs the fixed warp).
- **Open bugs:** none.
- **Waiting on the user:** nothing.
