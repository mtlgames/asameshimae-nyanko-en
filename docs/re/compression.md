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

## Identity build (phase 3)

**verified** (`tests/test_identity.py`): `tools/rompack.py unpack` decompresses all 20 blocks (flag byte 0 in
every one) to `blocks/<OFFSET>.bin`, keeps the packed bytes in `.lz`, and splits every remaining ROM byte into
`raw/<OFFSET>.dat` segments (segments tile the 1 MiB ROM with no gaps). `repack` reuses a block's `.lz` verbatim
while the stored `.bin` still decompresses from it, and recompresses an edited `.bin` with `tools/lz.py`;
with no edits the rebuilt ROM is byte-identical (`sha1 da6ac0d2c305c6c6fb8ab281560d2cf65648f048`).

Original packer vs `lz.compress` (**verified** by re-encoding every block's token stream to the exact original
bytes): the game's packer is a greedy match chooser (minimise encoded bits/byte, nearest distance on ties) over
all earlier positions, not an optimal parser (on `020000` its tail costs 4 bits more than a valid greedy
alternative). `lz.compress` uses a 2-byte hash chain (32 recent positions) with the same ratio rule; it is
valid on every block but only 4 of 20 blocks (`021D46`, `038000`, `058000`, `063B33`) come out identical to the
original packed bytes, and 15 more differ in 35 match choices total (mostly long zero runs / equal cost
candidates). Block `028BCC` is a degenerate valid stream (the bit stream is all zero bits: literal byte followed
by match(1,1) dist 1 over the whole block); it is not recompressed until edited, and then only through
`lz.compress`. Not a real block? It decodes to tile data and sits in the scanned list; never seen loaded by a
scene (`docs/status.md` open gaps).
