"""Phase 5 done-when tests: fonts, 2 MiB engine patch, marker ROM build + romdiff audit,
hook branch-target safety, width gate (boxes.py), and batches.py ADAPTER calibration."""
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches  # noqa: E402
import export_boxes  # noqa: E402
import fonts  # noqa: E402
import insert  # noqa: E402
import romdiff  # noqa: E402
from skill import SKILL  # noqa: E402

ROM = ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc"
SCRIPT = ROOT / "script"


def test_fonts_selftest():
    fonts.selftest()


@pytest.mark.skipif(not ROM.exists(), reason="no ROM dump")
def test_marker_rom_builds_and_passes_romdiff_writes_audit():
    with tempfile.TemporaryDirectory() as td:
        out_rom = Path(td) / "marker.sfc"
        writes = Path(td) / "writes.txt"
        rom, n = insert.build_patched_rom(ROM, SCRIPT, out_rom, marker=True, writes_path=writes)
        assert len(rom) == 0x200000
        assert rom[0x7FD7] == 0x0B
        assert n == 94
        res = subprocess.run(
            [sys.executable, "-X", "utf8", str(ROOT / "tools/romdiff.py"), str(ROM), str(out_rom), "--writes", str(writes)],
            capture_output=True, text=True,
        )
        assert res.returncode == 0, res.stdout + res.stderr


@pytest.mark.skipif(not ROM.exists(), reason="no ROM dump")
def test_asm_hooks_do_not_swallow_branch_targets():
    """Verify no branch/jump in bank 00 targets strictly inside multi-byte hooks ($00:B769..B76F or $00:B773..B77E)."""
    b0 = ROM.read_bytes()[:0x8000]
    dis = subprocess.run(
        [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/dis65816.py"), "--m8", "--x8", str(ROM), "00B000", "900"],
        capture_output=True, text=True, check=True,
    )
    forbidden = set(range(0xB76A, 0xB770)) | set(range(0xB774, 0xB77F))
    for line in dis.stdout.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        op = parts[3] if len(parts) > 3 else ""
        if op in ("BRA", "BNE", "BEQ", "BCS", "BCC", "BMI", "BPL", "BVC", "BVS", "JMP", "JSR"):
            for tok in parts[4:]:
                if tok.startswith("$") and len(tok) == 5:
                    try:
                        tgt = int(tok[1:], 16)
                    except ValueError:
                        continue
                    assert tgt not in forbidden, f"branch/call lands inside hook span: {line}"


def test_boxes_width_gate_exits_zero():
    with tempfile.TemporaryDirectory() as td:
        txt = Path(td) / "text_boxes.tsv"
        widths = Path(td) / "widths.tsv"
        n = export_boxes.export_text_tsv(txt, widths)
        assert n >= 115
        res = subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/boxes.py"), str(txt), str(ROOT / "docs/boxes.tsv"), "--root", str(ROOT)],
            capture_output=True, text=True,
        )
        assert res.returncode == 0, res.stdout + res.stderr


def test_batches_adapter_calibrated_limits():
    idx = batches.index()
    terms = batches.glossary()
    # Valid fits
    assert batches.problems(idx["prompt_03_can_call@04:B300"], "Call a cat\\nto a mark!", terms) == []
    assert batches.problems(idx["item_name_01_bonito@01:8AD8"], "Dried\\nBonito", terms) == []
    assert batches.problems(idx["oam_breed_amesho@0F:BE1C"], "American\\nShorthair", terms) == []
    assert batches.problems(idx["opt_val_normal@0F:C1FF"], "Normal", terms) == []
    assert batches.problems(idx["stage_plate_1@block:06BA4E+7400"], "STAGE 1\\nRooftop", terms) == []
    # Deliberate overflows caught
    assert batches.width_problems(idx["prompt_03_can_call@04:B300"], "12345678901")
    assert batches.width_problems(idx["item_name_01_bonito@01:8AD8"], "Supercalifragilistic")
    assert batches.width_problems(idx["opt_val_normal@0F:C1FF"], "ExtraordinarilyLong")
    assert batches.width_problems(idx["topbox_06_desc_bonito@01:87D8"], "Header\\nLine2\\n12345678901")
