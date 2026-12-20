# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 9. Release DONE 2026-12-21: `release/AsameshimaeNyanko_EN_v1.0.zip` (bps + readme) built and verified by
  `tools/release.py --version 1.0` (patch re-applied, patchaudit ok). NOT published: `gh release create` is for the
  owner. Final build sha1 is in the zip readme (agent playtest ch1/ch2 clean after fixes, see `docs/bugs.md`;
  option highlight margin + COM/Rules row shifts, QA 22/22 ok). Older build line below is superseded:
  - English: `build/asameshimae_en.sfc`, sha1 `f766ec9775540250a82666e91310fca4c2634626` (smoke ok; all 94 text entries + all 21 graphics redraws imported; 53/53 cold-boot scenes regenerated cleanly; 22/22 visual QA sheets `ok`; 2/2 story pass chapters `ok`; 92/93 text coverage shown + 1 unused waived; `boxes.py` 0 problems; 65/65 tests + `batches.py lint` ok).
  - Marker (2 MiB): `build/asameshimae_marker.sfc` (`boxes.py` 0 problems).
- **Done:** Phase 0 setup. Phase 1 recon (no text encoding: all text is tiles; LZ `tools/lz.py`; graphics survey
  G1-G24 `docs/re/graphics.md`). Phase 2 debug tool (`tools/debug/warp.lua`, 53 scenes including `win_special`).
  Phase 3 identity build. Phase 4 extract (`script/*.json`, 132 entries). Phase 5 engine spike + marker build
  (fonts `tools/fonts.py`, Asar patch `asm/patch.asm`, inserter `tools/insert.py`, width gate `docs/boxes.tsv`).
  Phase 6 translate (glossary, b001 + independent review, story pass both chapters `ok`, `docs/polish.md` ticked,
  21 graphics redraws in `gfx/rows.tsv` + `tools/gfx.py`). Phase 7 insert, fit, check (`tools/gfx_import.py`,
  `docs/re/allowed_ranges.txt`, `tests/test_phase7.py`).
  - Phase 8 QA in the emulator (2026-12-21):
    - Verified open gap: battle LZ blocks `01BA00`/`02BA00`/`033A00` hold per-breed battle animations only (no text;
      all battle BG3 text comes from shared `0F0000`).
    - Added `build/strings.tsv` (93 runtime CPU/WRAM addresses) and `build/text.tsv` generation to `tools/insert.py` +
      `tools/export_boxes.py` + `build.py`; added `docs/text_unshown.tsv` (waiving only unreferenced `0F:C016`),
      `tools/debug/cover.lua` (CPU read + `$420B` DMA coverage probe), `docs/visual-qa-brief.md`, and `tools/tour.py`
      (built on `pool.py`, 56 EN runs + 56 JP reference runs -> 22 paired EN|JP contact sheets including zoomed 2x
      dialogue/options/cats/match/graphics crops and live Super Ball `cat_out` signpost).
    - Extended `tools/debug/warp.lua` with `topview` (all 11 top_box + 7 item_name slots), `battleview` (all 8 battle
      bubbles), `cats_all` (all 4 breeds), `options_all` (all 13 option values & previews), and `cat_out`.
    - Fixed real visual defects caught by independent visual QA (`vqa.py antigravity:gemini-4-neon-high`) and story
      re-review (`review_agent.py`):
      - widened narrow stage plates 2–8 cleanly (`tools/insert.py` `_patch_stage_plates`) so none overflow their border
        and all 9 stage names centre cleanly;
      - removed stray hardcoded `!` on item pickups (`topbox_01`/`02`), moved `"Got it!"` to row 3, added 2 px left
        padding (`line_step=8`) on `item_name` labels, centred row 1 and padded rows 2–3 (`c_start=4`) on item
        descriptions (`topbox_06..11`);
      - vertically & horizontally centred all icon-adjacent `prompt_box` lines (`'s turn!`, `to pick!`, `passes!`,
        `now!!`, `wins!`) using strictly unused `0FC000` slots (preserving `$0A3..$0A8`, `$1C0..$1C4` `ITEM X`,
        `$1D0..$1D9`, `$1E0..$1E9`, `$1F0..$1F9`, locked by `test_match_hud_digits_preserved` in `tests/test_phase7.py`);
      - centred all 8 battle speech bubbles, added 2-row vertically-centred strips for `[cat] wins!`/`[cat] won it!` and
        4 px line-spaced `Ready!! / Battle!!`, widened COM Level option spacing in `asm/patch.asm` (`$C6`, step `$30`);
      - centred `gfx_04_opt_heading` (`w=224`), `gfx_19_password_heading` (`w=104`, right under the wooden signpost),
        `gfx_20_lose_retry_heading` (`x=8, w=240`, `"Want to\nTry Again?"`), and widened `tall` word space in
        `tools/gfx.py` for `First Move:`;
      - eliminated one-word last lines and rabbit-ear contact in `prompt_04`, `prompt_09`, `prompt_10`, `topbox_04`,
        `topbox_09`, `topbox_11`, `battle_bubble_06..08`, and re-verified both story chapters `ok`.
    - Gates verified on `build/asameshimae_en.sfc` (`f766ec97`): `qa_gate.py check` 22/22 `ok` (`scope` 0 scenes to
      re-tour), story pass 2/2 `ok`, `textcover.py` 92/93 shown + 1 waived (0 failing), `inkbox.py` centred checks
      passed, `ocr_jp.py` 0 unexpected Japanese, `freeze.py` 52/56 responsive (`pause` requires Start, 2P results fade
      to title on A), `boxes.py` 0 problems, `tools/check.py` 65/65 passed, `scene_states.py regen` 53/53 ok.
- **Next:** Phase 9 Release: configure `tools/release.py`, fill in `README.md` (with base ROM hashes and no template
  placeholders), add the 4 project-page screenshots under `docs/screenshots/`, run release-candidate `--passes 2`
  visual QA if needed and agent playtest across chapters, then run `python -X utf8 tools/release.py --version 1.0`
  (do NOT run `gh release create`).
- **Open gaps (debug tool):** `020000`/`021D46` unreferenced copies (confirmed never read during full tour).
- **Open bugs:** none.
- **Waiting on the user:** nothing.
