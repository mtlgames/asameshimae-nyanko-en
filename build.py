"""Build build/asameshimae_en.sfc (or build/asameshimae_marker.sfc with --marker).

    python -X utf8 build.py              -> build/asameshimae_en.sfc (patched once script/*.json has English, else identity)
    python -X utf8 build.py --marker     -> build/asameshimae_marker.sfc (Phase 5 marker + torture build)
    python -X utf8 build.py --identity   -> byte-identical repack via tools/rompack.py
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "tools"))
from check_rom import check  # noqa: E402
import export_boxes  # noqa: E402
import insert  # noqa: E402
import rompack  # noqa: E402

SRC = ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc"
UNPACKED = ROOT / "work" / "unpacked"
SCRIPT = ROOT / "script"
DEFAULT_OUT = ROOT / "build" / "asameshimae_en.sfc"
MARKER_OUT = ROOT / "build" / "asameshimae_marker.sfc"


def _has_translations() -> bool:
    for p in sorted(SCRIPT.glob("*.json")):
        if p.name == "graphics_text.json":
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        for e in doc.get("entries", []):
            if e.get("non_text") or e["id"] == "pause_box":
                continue
            if e.get("en"):
                return True
    return False


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--marker", action="store_true", help="build Phase 5 marker + glyph torture ROM")
    ap.add_argument("--identity", action="store_true", help="force byte-identical unpack/repack build")
    ap.add_argument("--out", type=Path, default=None, help="output ROM path")
    args = ap.parse_args(argv)

    check()
    if args.marker:
        out = args.out or MARKER_OUT
        writes = ROOT / "build" / "writes_marker.txt"
        rom, n = insert.build_patched_rom(SRC, SCRIPT, out, marker=True, writes_path=writes)
        print(f"built marker {out.relative_to(ROOT)} ({len(rom)} bytes, sha1 {rompack.sha1(rom)}, {n} entries)")
        return 0

    if not args.identity and _has_translations():
        out = args.out or DEFAULT_OUT
        writes = ROOT / "build" / "writes.txt"
        strings = ROOT / "build" / "strings.tsv"
        rom, n = insert.build_patched_rom(
            SRC, SCRIPT, out, marker=False, writes_path=writes, strings_path=strings
        )
        export_boxes.export_text_tsv(ROOT / "build" / "text.tsv")
        print(f"built {out.relative_to(ROOT)} ({len(rom)} bytes, sha1 {rompack.sha1(rom)}, {n} entries)")
        return 0

    out = args.out or DEFAULT_OUT
    if not (UNPACKED / "manifest.json").exists():
        rompack.unpack_rom(str(SRC), str(UNPACKED))
    rom, reused = rompack.repack_dir(str(UNPACKED))
    out.parent.mkdir(exist_ok=True)
    out.write_bytes(rom)
    print(f"built {out.relative_to(ROOT)} ({len(rom)} bytes, sha1 {rompack.sha1(rom)}, {reused} blocks reused)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
