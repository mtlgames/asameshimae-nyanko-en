# Asameshimae Nyanko English translation

Unofficial English fan translation of **Asameshimae Nyanko** (SNES, Zamuse, 1994): the source text and tools
that build the patch.

**Just want to play?** Download the patch from [Releases](../../releases) and follow its README. This repository holds
no game data you can play; you need your own dump of the Japanese game.

**Found a bug?** [Report it](../../issues/new/choose): untranslated text, typos, overflow, crashes. Attaching a savestate
helps most.

## Translation status

| Part | Status |
|---|---|
| Dialogue and prompts | Translated |
| Menus, items, system messages | Translated |
| Graphics with text (signs, headings, banners) | Translated |
| Title logo | Left in Japanese |
| Credits | English |

Known issues: none known (see [Issues](../../issues)).

## What's here

| Path | What it is |
|---|---|
| `script/` | Every text block: original Japanese and English. Translation fixes go here. |
| `glossary.md` | Binding names, terms and style rules. |
| `gfx/` | Text drawn as graphics: the redraw list. |
| `tools/` | Python build chain: extract, insert, lint, release. |
| `tests/` | pytest suite (ROM-dependent tests skip when the ROM is absent). |
| `docs/re/` | Reverse-engineering notes. |
| `docs/decisions.md`, `docs/status.md`, `docs/status.json` | Rulings with their reasons; current progress and open bugs; each phase's check and whether it passed. |
| `docs/fonts.md` | Fonts used and their licences. |
| `AGENTS.md` | Instructions for coding agents (`CLAUDE.md` points to it). |
| `.codex/agents/`, `.opencode/agents/` | Subagent types (translator, reviewer, visual QA, playtester, graphics) for Codex and opencode; Claude Code gets them from the plugin. |

## Build your own patched ROM

Needs Python 3.12+, Asar in `tools/asar/` and your own dump of the Japanese game.

```sh
git clone https://github.com/mtlgames/asameshimae-nyanko-en
cd asameshimae-nyanko-en
# copy your dump to: rom/Asameshimae Nyanko (Japan).sfc
#   (1,048,576 bytes, SHA-1 da6ac0d2c305c6c6fb8ab281560d2cf65648f048; the build refuses any other dump, see rom.sha1)
python -X utf8 build.py                                # -> build/asameshimae_en.sfc
python -X utf8 tools/check.py                          # tests + text lint
```

## Support

If you enjoy this translation, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/minhnhattonthat)

## Licence

Tools and English translation: MIT. The original Japanese text in `script/` is Zamuse's and is included only so
the translation can be checked against it. Asameshimae Nyanko is (c) its rights holders; this project is not
affiliated with them. Do not share patched ROMs.

The translation was made with extensive AI assistance (Claude by Anthropic). Corrections are very welcome.
