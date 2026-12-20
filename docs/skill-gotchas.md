# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- translation.md §Review: `review_agent.py` accepts only claude/codex/opencode; a harness naming `antigravity:<model>` (CLI `agy`, `agy -p --model M --effort E --mode plan`) can't be run through it.
- emulator-qa.md §Hooks: Mesen `L.pc()` inside a WRAM MVN stub reports the PC of the stub (`$10DE`), not the caller; read the stack or find who patches the stub's bank bytes.
- graphics.md §Survey: `tiles.py sweep` default zoom 1 gives 128x512 sheets, too small for reviewers to read kana; use `--zoom 2`.
- pipeline.md §Recon: a brute-force LZ scan must reject output overruns early, or false candidates with huge match lengths make the scan take tens of minutes.
