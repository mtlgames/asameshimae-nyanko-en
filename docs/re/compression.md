# Compression (LZ, `tools/lz.py`)

**verified**: `tools/lz.py` decompresses `0AB583` (file `053583`, the plaza/options screen block) and its output
equals the VRAM the game uploads from it (`7F3000 -> VRAM $6000` and `7F2000 -> VRAM $0000`, dump at frame 1500 of
the boot route, `work/qa/p1/ppu_001500.vram.bin`). `lz.py --selftest` round-trips `compress()` through `decompress()`.

## Routine

- `$00:86F8` (JSL), args pushed as bytes: src bank, src hi, src lo, dst bank, dst hi, dst lo (then JSL). Callers push
  immediates (`A9 bb 48 A9 hh 48 A9 ll 48 ...`, or `A9 bb 48 A2 llhh DA`): no central pointer table seen so far.
- Copies go through a WRAM stub at `$00:10DA` (`PHB; MVN dst,src; PLB; RTL`, template at ROM `$00:8939`); its bank
  bytes are patched per copy. Watch probes report the copy PC as `$10DE`.
- Bit reader `$87D0`, state `$10EE` (shift byte), `$10F2` (bits left), `$AB` (long pointer).

## Format

Header 5 bytes: `size` (u16, output bytes), `litlen` (u16, literal stream length), `flag` (u8).

- Literal stream: `src+5 .. src+5+litlen`, read in order.
- Bit stream: right after the literals, MSB first.
- Number code (`$87D0`): `0` = 1; `10x` = 2+x; `110xy` = 4+xy; `111` + k ones + `0` + (3+k) bits = 1 followed by
  those bits (8..15, 16..31, ...).
- Loop: n = number, copy n literals; stop if out == size. m = number of matches; m times: dist = number,
  len = number, copy len bytes from out-dist (overlap allowed, byte by byte). Stop if out == size, else repeat.
- `flag` != 0: the output is packed 4bpp (high nibble = left pixel, 4 bytes per row) and is converted to SNES 4bpp
  planar, 32 bytes a tile, after decompression (`$88D7`).
- The game stops only on out == size exactly (a block that overshoots hangs), so `decompress()` rejects overruns.

## Blocks

Blocks are big (one per screen: tiles + maps, up to `$A800` bytes into `$7F0000`). They are not stored back to back.
Known from `tools/debug/lzlog.lua` (logs every call with source and destination):

| CPU | File | Out | Screen |
|---|---|---|---|
| `01B954` | `00B954` | `$A000` | title (frame 118) |
| `0AB583` | `053583` | `$A800` | plaza menu sign, options screen (incl. its 16x16 OBJ glyph set at `+$7000`) |
| `0DBA4E` | `06BA4E` | `$7910` | island map |
| `078000` | `038000` | `$8200` | match screen |

Full ROM scan for valid blocks: see the block list in `docs/re/graphics.md`.
