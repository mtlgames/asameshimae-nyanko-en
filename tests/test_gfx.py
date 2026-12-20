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
