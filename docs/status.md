# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build (phase 2 debug tool passed 2026-12-20). Last build: copy of the dump (2026-12-20).
- **Done:** Phase 0 setup. Phase 1 recon (no text encoding: all text is tiles; LZ `tools/lz.py`; blocks
  `docs/re/blocks.tsv`; graphics survey G1-G24 `docs/re/graphics.md`; free space = expand to 2 MiB). Phase 2 debug
  tool: `tools/debug/warp.lua` + `tools/debug/scenes.tsv`, 45 scenes from a cold boot (menus, options, password,
  1P/2P cat select, map and match for stages 1-8 + final, roulette, battle, pause, quit prompt, win/lose/draw banners,
  つぎもガンバレ, retry, quit, 2P results, ending, credits) by menu route + timed RAM pokes; `scene_states.py regen`
  45/45 ok, proof shots `work/states/<scene>.png`. String viewer = scene `msgview` (all 16 prompt-box messages, both
  colour tables, in the game's own box). RAM map and flow: `docs/re/ram.md`. No SRAM (password only), so no save
  fixtures / `--sav-cases`.
- **Next:** Phase 3 identity build: unpack every LZ block and raw graphics source, repack, rebuilt ROM byte-identical
  (as a test). `lz.py` compress is a round-trip, not byte-identical to the game's packer: decide whether identity
  means "re-insert the original packed bytes when a block is unchanged" (likely) and test that.
- **Open gaps (debug tool):** item pick-up texts (G16: てにいれた, マタタビ, スーパーボール, ふぉっと~ん) not yet shown
  on screen; blocks `01BA00`, `020000`, `021D46`, `028BCC`, `02BA00`, `033A00` never loaded by any scene (guess:
  other stages' battle screens). The top box routine `$00:E326` (せんこうは etc.) is not in the viewer. Add scenes
  when phase 4/5 needs them.
- **Open bugs:** none.
- **Waiting on the user:** nothing. Note (non-blocking): the harness review agent `antigravity:gemini-4-neon-high` is
  not supported by the skill's `review_agent.py` (claude/codex/opencode only); the `agy` CLI is installed. A wrapper
  for `agy -p` is needed before phase-6+ independent reviews.
