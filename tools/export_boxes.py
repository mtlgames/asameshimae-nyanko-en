"""Export all script/*.json text entries to TEXT.tsv (id<TAB>group<TAB>jp<TAB>en) for boxes.py,
and export the font pixel width table to work/qa/widths.tsv for `boxes.py --widest`.

    python -X utf8 tools/export_boxes.py [--out work/qa/text_boxes.tsv] [--widths work/qa/widths.tsv]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import fonts  # noqa: E402

SCRIPT = ROOT / "script"
TOKEN = re.compile(r"\{[^}\n]*\}|[ⒶⓍⓎⒷ]")


def clean_for_boxes(text: str) -> str:
    return TOKEN.sub("", text).replace("\r", "").replace("\t", " ")


def export_text_tsv(out_path: Path, widths_path: Path | None = None) -> int:
    rows = []
    for p in sorted(SCRIPT.glob("*.json")):
        doc = json.loads(p.read_text(encoding="utf-8"))
        for e in doc.get("entries", []):
            if e.get("non_text"):
                continue
            jp = clean_for_boxes(e.get("jp", ""))
            en = clean_for_boxes(e.get("en", ""))
            if not jp and not en:
                continue
            rows.append(f"{e['id']}\t{e['box']}\t{jp}\t{en}")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("# id\tgroup\tjp\ten\n" + "\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    if widths_path is not None:
        wrows = [f"{ch}\t{fonts.WIDTH_8X8[ch]}" for ch in fonts.ASCII_CHARS]
        widths_path.parent.mkdir(parents=True, exist_ok=True)
        widths_path.write_text("\n".join(wrows) + "\n", encoding="utf-8", newline="\n")
    return len(rows)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "work/qa/text_boxes.tsv")
    ap.add_argument("--widths", type=Path, default=ROOT / "work/qa/widths.tsv")
    args = ap.parse_args(argv)
    n = export_text_tsv(args.out, args.widths)
    print(f"exported {n} text rows -> {args.out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
