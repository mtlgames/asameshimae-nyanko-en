# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool (phase 1 recon passed 2026-12-20). Last build: copy of the dump (2026-12-20).
- **Done:** Phase 0 setup. Phase 1 recon: no prior patch; no text encoding at all (every string is tiles: BG labels,
  per-screen 16x16 OBJ glyph sets + OAM record lists); LZ format decoded (`tools/lz.py`, verified against VRAM,
  compressor round-trips); 20 LZ blocks listed (`docs/re/blocks.tsv`, `tools/unpack.py`); graphics survey G1-G24
  (`docs/re/graphics.md`); free space plan = expand to 2 MiB (`docs/re/rom.md`). Index: `docs/re/README.md`.
- **Next:** Phase 2 debug tool. No SRAM: progress is a 4-symbol password (plaza sign -> パスワード). Find the stage
  variable / password check in RAM (`ramsearch.py`) to warp to each stage (1-5, スペシャル 6-8), the result/win/lose
  screens, two-player mode, ending and credits. Log `tools/debug/lzlog.lua` on each to see which blocks load
  (`020000`, `021D46`, `013A00`, `01BA00`, `02BA00`, `033A00`, `063B33` not yet seen loaded).
- **Open bugs:** none.
- **Waiting on the user:** nothing. Note (non-blocking): the harness review agent `antigravity:gemini-4-neon-high` is
  not supported by the skill's `review_agent.py` (claude/codex/opencode only); the `agy` CLI is installed. Phase 1
  used the plugin's read-only reviewer subagents for the sweep; a wrapper for `agy -p` is needed before phase-6+
  independent reviews.
