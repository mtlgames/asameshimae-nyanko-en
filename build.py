"""Build build/asameshimae_en.sfc from the checked dump. Phase 0: copies the dump; insertion steps come in later phases."""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.append(str(ROOT / "tools"))
from check_rom import check  # noqa: E402

SRC = ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc"
OUT = ROOT / "build" / "asameshimae_en.sfc"

if __name__ == "__main__":
    check()
    OUT.parent.mkdir(exist_ok=True)
    shutil.copyfile(SRC, OUT)
    print(f"built {OUT.relative_to(ROOT)}")
