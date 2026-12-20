# ROM layout and free space (phase 1)

## Header (`$00:FFC0`, file `007FC0`) - verified by reading the dump

- Title `ｱｻﾒｼﾏｴﾆｬﾝｺ` (half-width katakana), map mode `$20` (LoROM, SlowROM), cart type `$00` (ROM only: **no SRAM**,
  progress is by password), size `$0A` (1 MiB), SRAM `$00`, region `$00` (Japan), version 0.
- Checksum complement `$4913`, checksum `$B6EC`. Fix only at release (`bps.py snes-checksum`).
- File offset = `((addr & $7F0000) >> 1) | (addr & $7FFF)`.

## Layout (from the LZ scan and DMA logs)

- Banks of `$8000`: most start with an LZ block (one per screen, `docs/re/blocks.tsv`) followed by raw graphics the
  NMI uploader DMAs straight from ROM (e.g. block `038000` ends `03AB75`, raw tiles from `03AB75` = CPU `07AB75`).
- Raw 2bpp match texts and HUD: `0F8000-0FFFFF` (match BG3 chr = `0FC000-0FDFFF`, verified).
- Code: bank `$00` (decompressor `$86F8`, OAM-list writer `$B77F`, DMA uploaders `$8F52-$9400`), more in `$14` and
  others (not mapped yet).

## Free space

**Plan: expand to 2 MiB** (size byte `$7FD7` = `$0B`). Banks `$20-$3F` (file `100000-1FFFFF`) are then free and
reached by the LoROM mapper (**verified** in MesenCE: 2 MiB ROM with `$7FD7 = $0B` boots cleanly and CPU reads
`20:8000` -> file `100000` verbatim). Redrawn graphics and new OAM lists go there; LZ blocks that grow move there,
keeping each inside one bank.

Candidate runs inside the 1 MiB (runs of `$00`/`$FF` >= 256 bytes; **candidates only**, not proven unused - trap-fill
and tour before using any):

| File | Len | Byte |
|---|---|---|
| `00D138` | `$174` | FF |
| `00E1A7` | `$303` | FF |
| `01279B` | `$8E5` | 00 |
| `018C1E` | `$3E8` | 00 |
| `0296D0` | `$9B0` | 00 |
| `02A300` | `$580` | 00 |
| `02AAF8` | `$508` | 00 |
| `03ACF2` | `$EA9` | 00 |
| `044631` | `$1B20` | 00 |
| `047151` | `$602` | 00 |
| `0ED200` | `$600` | 00 |
| `0EDA00` | `$620` | 00 |
| `0EF3BF` | `$C55` | 00 |
| `0F0AEF` | `$517` | 00 |

(The 40+ shorter runs are left out.) Many `$00` runs sit
inside raw tile data (blank tiles), so prefer the expansion.
