# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- translation.md §Review: `review_agent.py` accepts only claude/codex/opencode; a harness naming `antigravity:<model>` (CLI `agy`, `agy -p --model M --effort E --mode plan`) can't be run through it.
- emulator-qa.md §Hooks: Mesen `L.pc()` inside a WRAM MVN stub reports the PC of the stub (`$10DE`), not the caller; read the stack or find who patches the stub's bank bytes.
- graphics.md §Survey: `tiles.py sweep` default zoom 1 gives 128x512 sheets, too small for reviewers to read kana; use `--zoom 2`.
- emulator-qa.md §Debug tool: mesen-headless has no second pad: `emu.setInput(buttons, 1)` lands on pad 1. For two-player screens copy JOY1 into the game's pad-2 RAM word with `L.on_write` (returning the value replaces it).
- emulator-qa.md §Debug tool: `scene_states.py` has no per-scene route, but warp.lua can queue one with `L.press` at load; menu-only games (no save, no map id) warp by route + timed pokes.
- emulator-qa.md §Debug tool: a ramdump probe in a reused `--out` dir leaves older, later-frame dumps behind; picking "the last dump" then reads a stale run. Clear the dir first.
- emulator-qa.md §Debug tool: for tilemap-only "text" a string viewer can copy the message's tilemap rows into the game's BG map shadow and set the game's DMA flag each frame, never touching the message id the game logic reads (here id 2 started a battle).
- pipeline.md §Recon: a brute-force LZ scan must reject output overruns early, or false candidates with huge match lengths make the scan take tens of minutes.
- platform-snes.md §Engine patching: proportional 8x8 OAM glyphs that use a non-zero background index for a highlight bar (e.g. index 3 = dark-blue normal, yellow selected) clip adjacent sprites on SNES because only index 0 is sprite-transparent; fill columns `>= advance` with index 0.
- platform-snes.md §Assemblers: Asar 1.91 deprecates `math pri on` and `warnpc` (use `asar 1.90` and `assert pc() <= $xxxxxx`) and requires a non-local parent label before `.local:` labels.
