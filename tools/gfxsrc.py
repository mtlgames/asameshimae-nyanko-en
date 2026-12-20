"""Locate graphics text on a BG layer from a ppudump.lua dump: tilemap cells under a screen rect, and a PNG of it.

    python -X utf8 tools/gfxsrc.py DUMPDIR LAYER X Y W H [--png OUT.png] [--zoom 3]

DUMPDIR holds ppu_*.vram.bin / .pal.bin / .ppu.txt (the last frame is used). LAYER 0-3 (BG1-BG4). X Y W H in screen
pixels (scroll applied). Prints one line per 8x8 cell: screen x,y  map entry  tile  pal  flips  VRAM byte addr.
Mesen's ppu.txt addresses are VRAM word addresses; everything printed here is a byte address.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent))
from skill import SKILL  # noqa: E402

sys.path.append(str(Path(SKILL) / "scripts"))
import tiles  # noqa: E402

BPP = {0: (2, 2, 2, 2), 1: (4, 4, 2, 0)}  # bg mode -> bpp per layer


def load(dump: Path):
    txt = sorted(dump.glob("ppu_*.ppu.txt"))[-1]
    stem = txt.name[: -len(".ppu.txt")]
    regs = dict(re.findall(r"^(\S+)=(\S+)$", txt.read_text(), re.M))
    vram = (dump / f"{stem}.vram.bin").read_bytes()
    cg = (dump / f"{stem}.pal.bin").read_bytes()
    return regs, vram, cg


def color(cg: bytes, i: int):
    v = cg[i * 2] | cg[i * 2 + 1] << 8
    return ((v & 31) << 3, (v >> 5 & 31) << 3, (v >> 10 & 31) << 3)


def cells(regs, vram, layer, x, y, w, h):
    """Yield (sx, sy, entry, tile, pal, hflip, vflip, chr byte addr, map byte addr) for each 8x8 cell in the rect."""
    mode = int(regs["ppu.bgMode"])
    bpp = BPP[mode][layer]
    L = f"ppu.layers[{layer}]."
    tmap = int(regs[L + "tilemapAddress"]) * 2
    chrb = int(regs[L + "chrAddress"]) * 2
    hs, vs = int(regs[L + "hscroll"]), int(regs[L + "vscroll"])
    dw, dh = regs[L + "doubleWidth"] == "true", regs[L + "doubleHeight"] == "true"
    for sy in range(y - y % 8, y + h, 8):
        for sx in range(x - x % 8, x + w, 8):
            mx, my = (sx + hs) // 8 % (64 if dw else 32), (sy + vs) // 8 % (64 if dh else 32)
            scr = (mx // 32) + (my // 32) * (2 if dw else 1)
            a = tmap + scr * 0x800 + ((my % 32) * 32 + mx % 32) * 2
            e = vram[a % 0x10000] | vram[(a + 1) % 0x10000] << 8
            t = e & 0x3FF
            yield sx, sy, e, t, e >> 10 & 7, bool(e & 0x4000), bool(e & 0x8000), (chrb + t * bpp * 8) % 0x10000, a, bpp, (sx + hs) % 8, (sy + vs) % 8


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dump", type=Path)
    ap.add_argument("layer", type=int)
    ap.add_argument("x", type=int)
    ap.add_argument("y", type=int)
    ap.add_argument("w", type=int)
    ap.add_argument("h", type=int)
    ap.add_argument("--png", type=Path)
    ap.add_argument("--zoom", type=int, default=3)
    ap.add_argument("--grid", action="store_true", help="print a compact tile-id/palette grid instead")
    a = ap.parse_args(argv)
    regs, vram, cg = load(a.dump)
    out = list(cells(regs, vram, a.layer, a.x, a.y, a.w, a.h))
    if a.grid:  # compact: one line per cell row, tile id + palette per cell
        for y in sorted({c[1] for c in out}):
            print(f"y{y:3d} x{out[0][0]:3d}: " + " ".join(f"{c[3]:03X}{c[4]}" for c in out if c[1] == y))
        out = []
    for sx, sy, e, t, p, hf, vf, ca, ma, bpp, *_ in out:
        print(f"{sx:3d},{sy:3d}  map@{ma:04X}={e:04X}  tile {t:03X} pal {p} {'H' if hf else '-'}{'V' if vf else '-'}  chr@{ca:04X} ({bpp}bpp)")
    if a.png:
        x0, y0 = a.x - a.x % 8, a.y - a.y % 8
        W = (a.x + a.w - x0 + 7) // 8 * 8
        H = (a.y + a.h - y0 + 7) // 8 * 8
        img = [[(0, 0, 0)] * W for _ in range(H)]
        for sx, sy, e, t, p, hf, vf, ca, ma, bpp, ox, oy in out:
            px = tiles.decode(f"snes{bpp}", vram[ca: ca + bpp * 8])
            for r in range(8):
                for c in range(8):
                    v = px[(7 - r if vf else r) * 8 + (7 - c if hf else c)]
                    img[sy - y0 + r][sx - x0 + c] = color(cg, p * (1 << bpp) + v) if v else (0, 0, 0)
        _png(a.png, img, a.zoom)
        print(f"wrote {a.png} ({W}x{H} px at x{a.zoom}; note: cells are on the 8px map grid, scroll offset ignored)")
    return 0


def _png(path, img, zoom):
    import struct
    import zlib
    H, W = len(img) * zoom, len(img[0]) * zoom
    raw = b"".join(b"\0" + bytes(c for px in row for _ in range(zoom) for c in px) for row in img for _ in range(zoom))
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))  # noqa: E731
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    sys.exit(main())
