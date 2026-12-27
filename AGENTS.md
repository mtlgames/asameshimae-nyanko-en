# Asameshimae Nyanko (SNES) English translation

Skill: translate-retro-game (Claude Code: plugin, enabled in .claude/settings.json; other agents: `$(python tools/skill.py)/SKILL.md`, the skill folder that command prints). Read it before ROM, text or QA work.

## Commands (run from repo root)
- Hooks:    `git config core.hooksPath tools/hooks` (once per clone)
- Build:    `python -X utf8 build.py`        -> build/asameshimae_en.sfc (checks the dump against `rom.sha1` first)
- Check:    `python -X utf8 tools/check.py`  (tests + lint; the pre-commit hook runs this)
- Smoke:    `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/asameshimae_en.sfc --out work/qa/smoke --route tools/routes/boot.txt --smoke`
- Warp:     `python -X utf8 "$(python tools/skill.py)/scripts/emu.py" build/asameshimae_en.sfc --out work/qa/warp --script tools/debug/warp.lua --var "SCENE='<name>'" --frames <scene's frames from scenes.tsv> --sheet` (scenes: `tools/debug/scenes.tsv`; never ask the user to play to a scene). Message viewer: scene `msgview` (`--var MSG_TABLE=2` for the other table; RAM map `docs/re/ram.md`)
- States:   `python -X utf8 tools/skill.py scene_states.py regen tools/debug/scenes.tsv --rom build/asameshimae_en.sfc --warp tools/debug/warp.lua --out work/states --jobs 6` (every scene from a cold boot, proof shot `work/states/<scene>.png`; rerun after code, font or graphics changes)
- Release:  `python -X utf8 tools/release.py --version X.Y` (patch + verify; never publish without the user)
- Clean:    `python -X utf8 "$(python tools/skill.py)/scripts/clean.py"` (published projects: lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original ROM: `rom/Asameshimae Nyanko (Japan).sfc` (1 MiB LoROM, no header; gitignored; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`). Emulator: this repo's own copy in `tools/mesen/` (MesenCE `qa-3`, https://github.com/mtlgames/MesenCE/releases/download/qa-3/Mesen_qa-3_Windows.zip; gitignored). Assembler `tools/asar/` (v1.91), patcher `tools/flips/` (v198), both via `"$(python tools/skill.py)/scripts/fetch_emu.py"`. Savestates: `work/states/`. Proof shots: `work/qa/shots/`; `docs/screenshots/` holds only the 4 project-page images.
- Text: `script/` (format set in phase 4). Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md` (no text encoding: all text is tiles; LZ via `tools/lz.py`, blocks via `tools/unpack.py`). Fonts and their licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: dispatch the agent types (translator, reviewer, visual-qa, playtester, graphics) shipped by the plugin as `translate-retro-game:<type>` (Claude Code), `.codex/agents/` (Codex) or `.opencode/agents/` (opencode), never general-purpose: their short tool list cuts each agent's start-up context from ~43k to ~9k tokens.
- The user's decisions, with the options and reasons: `docs/decisions.md`. Read it before asking the user anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Copy the attached save into `work/states/`, reproduce in the emulator, fix, commit with `Fixes #N`, and update `docs/status.md`.
- Gotchas: the harness runs `docs/status.json` checks in cmd.exe, which leaves `$(...)`, shell variables and single quotes as-is. Write checks as `python -X utf8 tools/skill.py <script>.py ARGS` with double quotes only.

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
