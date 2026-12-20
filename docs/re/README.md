# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| [rom.md](rom.md) | header, layout, free space (expand to 2 MiB) | header verified; free space candidates |
| [compression.md](compression.md) | LZ format, routine `$00:86F8`, `tools/lz.py` | verified (VRAM match, selftest) |
| [blocks.tsv](blocks.tsv) | every LZ block (scan), `tools/unpack.py` | 4 seen loaded, rest scan hits |
| [text.md](text.md) | no encoding; OAM record lists (options) | verified |
| [graphics.md](graphics.md) | graphics-text survey G1-G24 | tour + sweep |
| [ram.md](ram.md) | RAM map, game flow, prompt-box messages (debug tool basis) | verified by warp scenes |

Prior work: none. No English or other fan translation found (web search 2026-12-20; the game is on lists of
untranslated Super Famicom games).

Helpers: `tools/lz.py` (decompress/compress, `--selftest`), `tools/unpack.py` (all blocks to `work/blocks/`),
`tools/debug/lzlog.lua` (log decompressor calls). Free-space candidates: runs of `00`/`FF` >= 256 bytes in the dump.
