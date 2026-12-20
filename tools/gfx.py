"""Redraw graphics-text rows in English (phase 6) from gfx/rows.tsv and the English in script/graphics_text.json.

    python -X utf8 tools/gfx.py [ID ..] [--orig]     render gfx/out/<id>.png (English) and gfx/orig/<id>.png
    python -X utf8 tools/gfx.py --info ID            palette indices used in the row's rect, per cell palette

gfx/rows.tsv columns (tab-separated, '#' comments):
  id  dump  layer  x  y  w  h  clear  ink  outline  shadow  font  align
dump: a ppudump.lua dir (work/gfxsrc/<scene>, made from the original ROM with tools/gfxsrc.py's recipe); layer 0-3;
x y w h: the text rect in screen pixels on the 8 px map grid (scroll ignored, as in gfxsrc.py); clear: the palette
index the rect is filled with first ('-' keeps the art: only for text drawn over nothing), or eI/J/.. to erase those
indices (inpaint from above), ehI/J/.. (inpaint from the nearest kept pixel in the same row: horizontal bands),
either with @X,Y,W,H (relative to the rect): erase and letter only in that box, the rest of the rect stays as is
(a button bevel, a sign's edge); ink / outline / shadow: indices ('-' none); font: 8x16 | 8x8 | tiny | tall (tiny at
double height) | big (8x16 at double width) | squat (tiny in 5 rows); align: center | left | rot90 (centred, turned
a quarter left: reads bottom to top) | rot180 (upside down). Lines split at \\n, centred vertically. Output PNGs are RGB in the cells' own palettes at
x1, cell grid aligned, so phase 7 imports them with the tile list `gfxsrc.py` prints for the same rect.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT / "tools"))
import fonts  # noqa: E402

ROWS = ROOT / "gfx" / "rows.tsv"
OUT, ORIG = ROOT / "gfx" / "out", ROOT / "gfx" / "orig"


def rows():
    out = {}
    for line in ROWS.read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        c = line.split("\t")
        assert len(c) == 13, f"gfx/rows.tsv: {len(c)} columns in {line!r}"
        idx = lambda v: None if v == "-" else int(v)  # noqa: E731
        parts = c[7].split(";")
        clear, _, box = parts[0].partition("@")
        hfill = clear.startswith("eh")
        erase = [int(v) for v in clear[1 + hfill:].split("/")] if clear.startswith("e") else None
        extra_erases = []
        for ep in parts[1:]:
            ec, _, ebox = ep.partition("@")
            eh = ec.startswith("eh")
            extra_erases.append((
                [int(v) for v in ec[1 + eh:].split("/")],
                eh,
                tuple(int(v) for v in ebox.split(",")) if ebox else None,
            ))
        out[c[0]] = dict(id=c[0], dump=c[1], layer=int(c[2]), x=int(c[3]), y=int(c[4]), w=int(c[5]),
                         h=int(c[6]), clear=None if erase else idx(clear), erase=erase, hfill=hfill,
                         box=tuple(int(v) for v in box.split(",")) if box else None,
                         extra_erases=extra_erases, ink=int(c[8]),
                         outline=idx(c[9]), shadow=idx(c[10]), font=c[11], align=c[12])
    return out


def english():
    doc = json.loads((ROOT / "script" / "graphics_text.json").read_text(encoding="utf-8"))
    return {e["id"]: e.get("en", "") for e in doc["entries"]}


def region(r):
    """(index grid, palette grid, colour fn) for the row's rect, from the dump, or for dump
    rom:OFFSET:PALDUMP:SUBPAL from 4bpp ROM tiles in 16-column sprite-sheet order (layer is ignored)."""
    import gfxsrc
    if r["dump"].startswith("rom:"):
        _, off, paldump, sub = r["dump"].split(":")
        rom = (ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc").read_bytes()
        _, _, cg = gfxsrc.load(ROOT / paldump)
        idx = [[0] * r["w"] for _ in range(r["h"])]
        for Y in range(r["h"]):
            for X in range(r["w"]):
                ty, tx = (r["y"] + Y) // 8, (r["x"] + X) // 8
                a = int(off, 16) + (ty * 16 + tx) * 32
                idx[Y][X] = gfxsrc.tiles.decode("snes4", rom[a: a + 32])[(r["y"] + Y) % 8 * 8 + (r["x"] + X) % 8]
        return idx, [[int(sub) * 16] * r["w"] for _ in range(r["h"])], (lambda i, base: gfxsrc.color(cg, base + i) if i else (0, 0, 0))
    regs, vram, cg = gfxsrc.load(ROOT / r["dump"])
    idx = [[0] * r["w"] for _ in range(r["h"])]
    pal = [[0] * r["w"] for _ in range(r["h"])]
    for sx, sy, e, t, p, hf, vf, ca, ma, bpp, *_ in gfxsrc.cells(regs, vram, r["layer"], r["x"], r["y"], r["w"], r["h"]):
        px = gfxsrc.tiles.decode(f"snes{bpp}", vram[ca: ca + bpp * 8])
        for yy in range(8):
            for xx in range(8):
                Y, X = sy - r["y"] + yy, sx - r["x"] + xx
                if 0 <= Y < r["h"] and 0 <= X < r["w"]:
                    idx[Y][X] = px[(7 - yy if vf else yy) * 8 + (7 - xx if hf else xx)]
                    pal[Y][X] = p * (1 << bpp)
    return idx, pal, (lambda i, base: gfxsrc.color(cg, base + i) if i else (0, 0, 0))


def mask_for(text, r):
    """1/0 text mask (w x h) in the row's font."""
    lines = text.replace("\\n", "\n").split("\n")
    w, h = r["w"], r["h"]
    font = r["font"]
    base = {"tall": "tiny", "big": "8x16", "squat": "tiny"}.get(font, font)
    wide = 2 if font == "big" else 1
    gh = 16 if base == "8x16" else 8
    tall = 2 if font == "tall" else 1
    src = [0, 2, 3, 5, 6] if font == "squat" else [yy // tall for yy in range(gh * tall)]  # squat keeps t's bar
    lh = len(src)
    canvas = [[0] * w for _ in range(h)]
    y0 = (h - lh * len(lines)) // 2
    for li, line in enumerate(lines):
        if font == "tall":
            line = line.replace(" ", "  ")
        c = fonts.render_prop_canvas([line], w // wide, gh, font=base, ink=1, bg=0, align=r["align"], valign="top")
        for yy in range(lh):
            for xx in range(w):
                Y = y0 + li * lh + yy
                if 0 <= Y < h and c[src[yy]][xx // wide]:
                    canvas[Y][xx] = 1
        if fonts.measure_px(line, base) * wide - 1 > w - (2 if r["outline"] is not None else 0):
            raise ValueError(f"{r['id']}: {line!r} is {fonts.measure_px(line, base) * wide}px, rect {w}px")
    return canvas


def text_mask(text, r):
    """mask_for over the whole rect, the text set in the row's box (the rect if none), turned for rot90/rot180."""
    bx, by, bw, bh = r["box"] or (0, 0, r["w"], r["h"])
    rot = r["align"].startswith("rot")
    m = mask_for(text, dict(r, w=bh if r["align"] == "rot90" else bw, h=bw if r["align"] == "rot90" else bh,
                            align="center" if rot else r["align"]))
    if r["align"] == "rot90":
        m = [list(row) for row in zip(*m)][::-1]  # a quarter turn left: the text's end at the top
    elif r["align"] == "rot180":
        m = [row[::-1] for row in m[::-1]]
    full = [[0] * r["w"] for _ in range(r["h"])]
    for y, row in enumerate(m):
        full[by + y][bx: bx + bw] = row
    return full

def redraw_grid(r, text, idx, orig_pal, col=None, pal_map=None):
    from collections import Counter
    m = text_mask(text, r)
    h, w = r["h"], r["w"]
    bx, by, bw, bh = r["box"] or (0, 0, w, h)
    # Full-clear overlays (e.g. win/lose headings on BG1) use one uniform palette across the entire rect:
    # the commonest palette among non-clear (original lettering) pixels, so centered English landing on
    # formerly-empty cells doesn't inherit a wrong cell palette (Phase 7 writes this palette to the tilemap).
    if r["clear"] is not None:
        non_clear = Counter(orig_pal[y][x] for y in range(h) for x in range(w) if idx[y][x] != r["clear"])
        p0 = (non_clear or Counter(p for row in orig_pal for p in row)).most_common(1)[0][0]
        pal = [[p0] * w for _ in range(h)]
        out = [[r["clear"]] * w for _ in range(h)]
    else:
        pal = [row[:] for row in orig_pal]
        out = [row[:] for row in idx]
        p0 = Counter(p for row in pal for p in row).most_common(1)[0][0]

    def apply_erase(grid, er_indices, hfill, er_box):
        ex, ey, ew, eh = er_box or (0, 0, w, h)
        common = {}
        for y in range(h):
            for x in range(w):
                if grid[y][x] not in er_indices:
                    common.setdefault(pal[y][x], Counter())[grid[y][x]] += 1
        src = [row[:] for row in grid]
        for y in range(ey, ey + eh):
            for x in range(ex, ex + ew):
                if src[y][x] in er_indices:
                    p = pal[y][x]
                    kept = lambda yy, xx: pal[yy][xx] == p and src[yy][xx] not in er_indices  # noqa: E731
                    side = next((src[y][xx] for d in range(1, w) for xx in (x - d, x + d)
                                 if 0 <= xx < w and kept(y, xx)), None) if hfill else None
                    up = next((src[yy][x] for yy in range(y - 1, -1, -1) if kept(yy, x)), None)
                    grid[y][x] = next((v for v in (side, up) if v is not None),
                                      common.get(p, Counter({0: 1})).most_common(1)[0][0])

    if r["erase"]:
        apply_erase(out, r["erase"], r["hfill"], r["box"])
    for er_indices, eh, ebox in r.get("extra_erases", ()):
        apply_erase(out, er_indices, eh, ebox)
    near = lambda y, x, d: any(0 <= y + dy < h and 0 <= x + dx < w and m[y + dy][x + dx] for dy, dx in d)  # noqa: E731
    ring = [(a, b) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b]
    bpp_n = 4 if r["layer"] == 2 and not r["dump"].startswith("rom:") else 16  # mode 1: BG3 is 2bpp

    def match(i, p):
        if p == p0 or i is None:
            return i
        if pal_map is not None and (p, i) in pal_map:
            return pal_map[(p, i)]
        if col is None:
            raise ValueError(f"{r['id']}: missing pal_map for palette {p} index {i}")
        want = col(i, p0)
        return min(range(1, bpp_n), key=lambda j: sum((a - b) ** 2 for a, b in zip(col(j, p), want)))

    for y in range(h):
        for x in range(w):
            p = pal[y][x]
            if m[y][x]:
                out[y][x] = match(r["ink"], p)
            elif r["shadow"] is not None and near(y, x, [(-1, -1)]):
                out[y][x] = match(r["shadow"], p)
            elif r["outline"] is not None and near(y, x, ring):
                out[y][x] = match(r["outline"], p)
    return out, pal, col, idx, orig_pal


def redraw(r, text):
    idx, orig_pal, col = region(r)
    return redraw_grid(r, text, idx, orig_pal, col=col)


def png(path, grid, pal, col, zoom=1):
    import gfxsrc
    gfxsrc._png(path, [[col(v, pal[y][x]) for x, v in enumerate(row)] for y, row in enumerate(grid)], zoom)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--info")
    ap.add_argument("--zoom", type=int, default=1)
    a = ap.parse_args(argv)
    R, EN = rows(), english()
    if a.info:
        idx, pal, _ = region(R[a.info])
        from collections import Counter
        print(Counter((p, i) for ri, pi in zip(idx, pal) for i, p in zip(ri, pi)).most_common())
        return 0
    bad = 0
    for rid in a.ids or R:
        r = R[rid]
        text = EN.get(rid, "")
        if not text:
            print(f"{rid}: no English yet")
            bad = 1
            continue
        out, pal, col, idx, orig_pal = redraw(r, text)
        png(OUT / f"{rid}.png", out, pal, col, a.zoom)
        png(ORIG / f"{rid}.png", idx, orig_pal, col, a.zoom)
        print(f"{rid}: {text!r} -> gfx/out/{rid}.png ({r['w']}x{r['h']})")
    return bad


if __name__ == "__main__":
    sys.exit(main())
