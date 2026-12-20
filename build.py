"""Build build/asameshimae_en.sfc from the checked dump and the unpacked source tree.

Phase 3: unpack the ROM into work/unpacked once (all LZ blocks decompressed, raw segments split out),
then repack it; unchanged blocks are reused verbatim so the build is byte-identical to the dump.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "tools"))
from check_rom import check  # noqa: E402
import rompack  # noqa: E402

SRC = ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc"
UNPACKED = ROOT / "work" / "unpacked"
OUT = ROOT / "build" / "asameshimae_en.sfc"

if __name__ == "__main__":
    check()
    if not (UNPACKED / "manifest.json").exists():
        rompack.unpack_rom(str(SRC), str(UNPACKED))
    rom, reused = rompack.repack_dir(str(UNPACKED))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(rom)
    print(f"built {OUT.relative_to(ROOT)} ({len(rom)} bytes, sha1 {rompack.sha1(rom)}, {reused} blocks reused)")
