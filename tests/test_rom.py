import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))


def test_rom_sha1():
    from check_rom import check
    check()  # sys.exit on missing or wrong dump
