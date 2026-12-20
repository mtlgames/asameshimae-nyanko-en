"""Phase 6 graphics redraws: every Japanese graphics-text row has a redraw row in gfx/rows.tsv (or is kept Japanese in
script/keep_jp.txt), and every redraw renders with its English inside its rect."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402

JP = re.compile(r"[\u3040-\u30fa\u30fc-\u30ff\u4e00-\u9fff]")  # kana and kanji; not ・ (in a Latin copyright line)


def test_every_japanese_graphics_row_is_redrawn_or_kept():
    entries = json.loads((ROOT / "script" / "graphics_text.json").read_text(encoding="utf-8"))["entries"]
    kept = {ln.split("@")[0] for ln in (ROOT / "script" / "keep_jp.txt").read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")}
    rows = gfx.rows()
    missing = [e["id"] for e in entries if JP.search(e["jp"]) and e["id"] not in rows and e["id"] not in kept]
    assert not missing, f"graphics rows with no redraw and not kept Japanese: {missing}"
    assert all(gfx.english().get(i) for i in rows), "a redraw row has no English"


@pytest.mark.parametrize("rid", sorted(gfx.rows()))
def test_redraw_renders(rid):
    r = gfx.rows()[rid]
    dump = r["dump"].split(":")[2] if r["dump"].startswith("rom:") else r["dump"]
    if not (ROOT / dump).exists() or not (ROOT / "rom").exists():
        pytest.skip(f"no PPU dump {dump} (make it with tools/gfxsrc.py's recipe)")
    out, *_ = gfx.redraw(r, gfx.english()[rid])  # raises if the English overflows the rect
    assert len(out) == r["h"] and len(out[0]) == r["w"]

# rows where art in the lettering's own indices touches the text and runs past the box, with that exact spill
# (l, r, t, b): checked by eye 2026-12-21; a changed rect gives a different spill and needs a new look
SPILL_WAIVED = {
    "gfx_17_cat_out_sign": ((0, 1, 0, 0), "the sign's frame shading is index 12 too (x=28)"),
    "gfx_17b_cat_out_sign_turned": ((0, 1, 1, 0), "the sign's top edge and right shading are index 12 too"),
    "gfx_19_password_heading": ((0, 12, 3, 7), "wood-grain highlight line at y=92 (index 15) connects to the sign's right border (index 12/13) across the widened 104px sign rect; checked visually 2026-12-21"),
}

@pytest.mark.parametrize("rid", sorted(gfx.rows()))
def test_redraw_covers_the_japanese(rid):
    """rectcover.py on the original around each row's text box: no stroke left outside it, and the redraw changes
    no pixel of the rect outside the box (a bevel, a sign's edge, a border bar)."""
    from skill import SCRIPTS
    sys.path.insert(0, SCRIPTS)
    import rectcover
    r = gfx.rows()[rid]
    dump = r["dump"].split(":")[2] if r["dump"].startswith("rom:") else r["dump"]
    if not (ROOT / dump).exists() or not (ROOT / "rom").exists():
        pytest.skip(f"no PPU dump {dump}")
    bx, by, bw, bh = r["box"] or (0, 0, r["w"], r["h"])
    x0, y0 = max(r["x"] - 4, 0), max(r["y"] - 4, 0)
    x1, y1 = r["x"] + r["w"] + 4, r["y"] + r["h"] + 4
    if not r["dump"].startswith("rom:"):
        x1, y1 = min(x1, 256), min(y1, 224)
    idx, pal, _ = gfx.region(dict(r, x=x0, y=y0, w=x1 - x0, h=y1 - y0))
    # ink = the row's lettering indices only (busy art around a label would otherwise all count as ink)
    # (rectcover.spill's own background guess flips on a binary mask with art in the margin, so flood here)
    ink = {(x, y) for y, ri in enumerate(idx) for x, i in enumerate(ri) if (i in r["erase"] if r["erase"] else i != r["clear"])}
    X0, Y0 = r["x"] + bx - x0, r["y"] + by - y0
    todo = [p for p in ink if X0 <= p[0] < X0 + bw and Y0 <= p[1] < Y0 + bh]
    seen = set(todo)
    while todo:
        x, y = todo.pop()
        for q in ((x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1)):
            if q in ink and q not in seen:
                seen.add(q)
                todo.append(q)
    spill = (max(0, X0 - min(x for x, _ in seen)), max(0, max(x for x, _ in seen) - (X0 + bw - 1)),
             max(0, Y0 - min(y for _, y in seen)), max(0, max(y for _, y in seen) - (Y0 + bh - 1))) if seen else (0,) * 4
    allowed = SPILL_WAIVED.get(rid, ((0,) * 4,))[0]
    assert spill == allowed, f"{rid}: Japanese (or art in its colours) runs past the box by l/r/t/b {spill}"
    out, pal, _, orig, _ = gfx.redraw(r, gfx.english()[rid])
    if r["clear"] is not None:
        assert len({p for row in pal for p in row}) == 1, f"{rid}: full-clear overlay must use one uniform palette"
    moved = rectcover.outside(orig, out, [(bx - 1, by - 1, bw + 2, bh + 2)])  # 1 px for the outline/shadow
    assert not moved, f"{rid}: redraw changes {len(moved)} px outside its box, first {moved[:3]}"
