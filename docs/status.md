# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build (phase 4 extract passed 2026-12-21). Last build: `build/asameshimae_en.sfc`, sha1
  `da6ac0d2c305c6c6fb8ab281560d2cf65648f048` (identical to dump, 2026-12-21).
- **Done:** Phase 0 setup. Phase 1 recon (no text encoding: all text is tiles; LZ `tools/lz.py`; blocks
  `docs/re/blocks.tsv`; graphics survey G1-G24 `docs/re/graphics.md`; free space = expand to 2 MiB). Phase 2 debug
  tool: `tools/debug/warp.lua` + `tools/debug/scenes.tsv`, 45 scenes from a cold boot (`scene_states.py regen` 45/45 ok,
  proof shots `work/states/<scene>.png`); message viewer = scene `msgview`. RAM map and flow: `docs/re/ram.md`. No SRAM
  (password only). Phase 3 identity build (`tests/test_identity.py`): `tools/rompack.py` unpacks/repacks all 20 LZ
  blocks + raw segments byte-identical. Phase 4 extract (`tools/extract.py`, `tools/batches.py`, `tests/test_extract.py`):
  extracted 6 JSON files (`script/*.json`: 129 entries, 119 text) covering `04:B200..BA7F` (17 prompt boxes),
  `01:8558..8B47` (11 top/item boxes + 7 item pickup names), `01:8000..8557` (banners, HUD sides, 8 battle bubbles),
  `03:A000..A431` (pause/quit boxes, stage plate pointers), `04:A7B0..A96F` (battle X/Y/B menu), `04:BA80..BEF1` (HUD
  mode + stage anims/clock), `06BA4E+7400..790F` (9 stage plates), `0F:BD24..C236` (18 OAM lists + 13 8x8 tile-strings
  + pointer tables `0F:BE14`, `0F:BE7C`, `0F:BE86`, `0F:C1D9`), and `graphics_text.json` (G1-G24 + plaza graffiti
  `デスにゃんこ`). Exact byte-for-byte roundtrip + contiguous coverage + pointer verification pass against original ROM.
- **Next:** Phase 5 engine spike and marker build: expand ROM to 2 MiB (verify mapper read), design English font /
  tile-and-OAM replacement plan, build marker ROM, measure every box group in-game (`docs/boxes.tsv`, `boxes.py`).
- **Open gaps (debug tool):** item pickup/use screen (G16: `0FF400` overlaid at VRAM `$B200`, verified in `test_topbox_0_4_ff400_at_b200.png` and `$00:F8DE`) not yet warped in-game; `01BA00`/`02BA00`/`033A00` are battle blocks for other cats (`$00:8D6E`); `020000`/`021D46` are unreferenced copies of `0FB200`/`0FE800`. Add item warp scene if needed in phase 5/8.
- **Open bugs:** none.
- **Waiting on the user:** nothing. Note (non-blocking): the harness review agent `antigravity:gemini-4-neon-high` is
  not supported by the skill's `review_agent.py` (claude/codex/opencode only); the `agy` CLI is installed. A wrapper
  for `agy -p` is needed before phase-6+ independent reviews.
