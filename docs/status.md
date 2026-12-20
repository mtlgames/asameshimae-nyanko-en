# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 8. QA in the emulator (phase 7 insert, fit, check passed 2026-12-21). Last builds:
  - English: `build/asameshimae_en.sfc`, sha1 `559cb1a9cc7e9dad13830ec376bef43625d91a6b` (smoke ok; all 94 text entries + all 21 graphics redraws imported; 53/53 cold-boot scenes regenerated cleanly).
  - Marker (2 MiB): `build/asameshimae_marker.sfc` (`boxes.py` 0 problems).
- **Done:** Phase 0 setup. Phase 1 recon (no text encoding: all text is tiles; LZ `tools/lz.py`; graphics survey
  G1-G24 `docs/re/graphics.md`). Phase 2 debug tool (`tools/debug/warp.lua`, 53 scenes including `win_special`).
  Phase 3 identity build. Phase 4 extract (`script/*.json`, 132 entries). Phase 5 engine spike + marker build
  (fonts `tools/fonts.py`, Asar patch `asm/patch.asm`, inserter `tools/insert.py`, width gate `docs/boxes.tsv`).
  Phase 6 translate (glossary, b001 + independent review, story pass both chapters `ok`, `docs/polish.md` ticked,
  21 graphics redraws in `gfx/rows.tsv` + `tools/gfx.py`).
  - Phase-6 review fixes (2026-12-21, `H:\translation\.harness\reviews\asameshimae-nyanko-en-phase6.md`): added
    `gfx_18b_win_special_heading` (`block:063B33+8000`, `$1143=$FF`, `"Special Stage!\nEnter the Password!"`),
    `win_special` warp scene + PPU dump, chapter 1 story-pass re-review (`ok`); fixed uniform palette 5 on
    full-clear headings (`gfx_18`, `gfx_18b`, `gfx_20`) in `tools/gfx.py`; cleared HUD Red `y=168` orphaned shadow
    pixels (`h=24`); fixed `gfx_19_password_heading` metadata (`block:063B33+7800` BG1); deduplicated
    `docs/polish.md`; fixed `battle` warp to poke battle start (`$76 |= 1`) deterministically and refreshed
    `work/qa/shots/battle.png` and `work/qa/text_boxes.tsv`.
  - Phase 7 insert, fit, check (2026-12-21): `tools/gfx_import.py` wired into `tools/insert.py` + `build.py`,
    re-importing all 21 graphics redraws directly from the original ROM + decompressed LZ blocks (standalone build,
    no dependency on gitignored `work/gfxsrc/`; bit-for-bit verified against `tools/gfx.py` PPU-dump renders):
    - raw bank 09 title prompt (`04E3D1-04E850`), BG3 first-move heading (`0FC000`), BG2 HUD Blue/Red (18 tiles in
      `0F8000`), OBJ cat "Out" sign + 2 tumbling frames across all 4 identical copies (`080000/088000/090000/098000`);
    - LZ block `053583` (`$21:8000`): Plaza graffiti (`+2000`) and Options heading + 5 buttons (`+A000`);
    - LZ block `06BA4E` (`$22:8000`): Island map Breakfast Island banner (`+6800`);
    - LZ block `063B33` (relocated at `$00:9521` -> `$23:8000` in `asm/patch.asm`): win/win_special/lose headings
      with uniform palette 5, password signboard heading in both `+7800` and `+8000`, and Retry/Quit buttons.
    - `docs/re/allowed_ranges.txt` + `tests/test_phase7.py`: `romdiff.py --writes` audit, `romdiff.py` allowed
      ranges (with 00/FF Asar hook range derivation), table completeness, LZ roundtrip + palette 5 check, 4-copy
      OBJ check, LZ hook branch-target check. `tools/check.py` (64 tests + `batches.py lint`) green; `scene_states.py
      regen` 53/53 ok on `build/asameshimae_en.sfc`; all redrawn graphics visually verified in cold-boot shots.
- **Next:** Phase 8 QA in the emulator: run full scene tours + `msgview` (both tables) + item pickup/use + options
  + map + match + battle + result/ending tours on `build/asameshimae_en.sfc`, generate contact sheets and zoomed
  crops (`--zoom 2`), run `qa_gate.py` + `vqa.py` / `tools/review_agy.py` (`antigravity:gemini-4-neon-high`) for
  independent visual-QA verdicts, run `inkbox.py` on centred/choice boxes, run `ocr_jp.py` backstop, and verify
  `textcover.py` exits 0.
- **Open gaps (debug tool):** `01BA00`/`02BA00`/`033A00` battle blocks for other stages/cats (check in phase 8 if
  any text differs from `013A00`); `020000`/`021D46` unreferenced copies.
- **Open bugs:** none.
- **Waiting on the user:** nothing.
