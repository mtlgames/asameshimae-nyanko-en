"""Phase 7 (Insert, fit, check) verification tests.

Builds a fresh English ROM into a temporary directory (never relying on a stale build/ artifact) and verifies:
  - romdiff.py --writes audit (no overlaps, no clobbers, every orig byte matched, zero untracked diffs)
  - romdiff.py allowed-ranges audit (asm/patch.asm ranges derived from 00/FF assemblies + docs/re/allowed_ranges.txt)
  - all 21 graphics redraws imported, bit-exact with PPU-dump previews when dumps exist, all 4 cat OBJ copies identical
  - all 3 relocated LZ blocks ($21/$22/$23) decompress to their exact original sizes, with uniform palette 5 on
    win_next / win_special / lose_retry headings
  - every script table writes every non-data English entry
  - no asm hook swallows a branch target
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import gfx  # noqa: E402
import gfx_import  # noqa: E402
import insert  # noqa: E402
import lz  # noqa: E402
import romdiff  # noqa: E402
from skill import SKILL  # noqa: E402

ROM = ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc"
SCRIPT = ROOT / "script"
ALLOWED_FILE = ROOT / "docs" / "re" / "allowed_ranges.txt"


@pytest.fixture(scope="module")
def built_en_rom():
    if not ROM.exists():
        pytest.skip("no ROM dump")
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "en.sfc"
        writes = Path(td) / "writes.txt"
        rom, n = insert.build_patched_rom(ROM, SCRIPT, out, marker=False, writes_path=writes)
        yield ROM.read_bytes(), rom, n, romdiff.load_writes(writes)


def _load_allowed_ranges() -> list[range]:
    ranges: list[range] = []
    for line in ALLOWED_FILE.read_text(encoding="utf-8").splitlines():
        s = line.split("#", 1)[0].strip()
        if not s:
            continue
        lo_s, _, hi_s = s.partition("-")
        lo = int(lo_s, 16)
        hi = int(hi_s, 16) if hi_s else lo
        ranges.append(range(lo, hi + 1))
    return ranges


def _asm_hook_ranges() -> list[range]:
    """Assemble asm/patch.asm onto all-00 and all-FF 2 MiB images; every byte either run changes is an asm site."""
    changed: set[int] = set()
    with tempfile.TemporaryDirectory() as td:
        for fill in (0x00, 0xFF):
            p = Path(td) / f"fill_{fill:02x}.sfc"
            base = bytes([fill]) * 0x200000
            p.write_bytes(base)
            res = subprocess.run(
                [str(insert.ASAR), "--fix-checksum=off", "--no-title-check", str(insert.PATCH_ASM), str(p)],
                capture_output=True, check=True,
            )
            after = p.read_bytes()
            changed.update(i for i, (a, b) in enumerate(zip(base, after)) if a != b)
    if not changed:
        return []
    out: list[range] = []
    s = sorted(changed)
    lo = hi = s[0]
    for x in s[1:]:
        if x == hi + 1:
            hi = x
        else:
            out.append(range(lo, hi + 1))
            lo = hi = x
    out.append(range(lo, hi + 1))
    return out


def test_en_rom_passes_writes_and_allowed_ranges(built_en_rom):
    orig, new, n, writes = built_en_rom
    assert len(new) == 0x200000
    assert n == 94 + len(gfx.rows())  # 94 text entries + 21 graphics redraws

    errs_w, ok_w = romdiff.check(orig, new, [], writes)
    assert not errs_w, "romdiff --writes failed:\n" + "\n".join(errs_w)
    assert ok_w > 0

    allowed = _load_allowed_ranges() + _asm_hook_ranges()
    errs_a, ok_a = romdiff.check(orig, new, allowed, [])
    assert not errs_a, "romdiff allowed ranges failed:\n" + "\n".join(errs_a)
    assert ok_a == ok_w


def test_every_table_writes_all_english_entries(built_en_rom):
    _orig, _new, _n, writes = built_en_rom
    writers = [w[3] for w in writes]

    def count_en(fname: str, box: str | None = None) -> int:
        doc = json.loads((SCRIPT / fname).read_text(encoding="utf-8"))
        return sum(
            1 for e in doc["entries"]
            if not e.get("non_text") and e.get("en") and (box is None or e.get("box") == box)
        )

    assert sum(1 for w in writers if w.startswith("prompt:")) == count_en("prompt_box.json")
    assert sum(1 for w in writers if w.startswith("topbox:")) == count_en("top_box.json", "top_box")
    assert sum(1 for w in writers if w.startswith("item:")) == count_en("top_box.json", "item_name")
    assert sum(1 for w in writers if w.startswith("battle:")) == count_en("match_ui.json", "battle_bubble")
    assert sum(1 for w in writers if w.startswith("hud_mode:hud_mode_")) == count_en("match_ui.json", "hud_mode")
    assert sum(1 for w in writers if w.startswith("tstr:")) == count_en("oam_lists.json", "tile_str_opt")
    assert sum(1 for w in writers if w.startswith("oam:")) == 20  # 19 OAM lists + 1 non-text opt_boxes


def test_relocated_lz_blocks_and_uniform_heading_palettes(built_en_rom):
    _orig, new, _n, _writes = built_en_rom
    for bank_off, expected_len in ((0x108000, 0xA800), (0x110000, 0x7910), (0x118000, 0x8800)):
        raw, _ = lz.decompress(new, bank_off)
        assert len(raw) == expected_len, f"LZ at {bank_off:06X} decompressed to {len(raw):X}, expected {expected_len:X}"

    # Verify uniform palette 5 on all rewritten heading cells in 063B33 (+7800, +8000, +7000)
    res_blk, _ = lz.decompress(new, 0x118000)
    rows = gfx.rows()
    for rid, tm in (
        ("gfx_18_win_next_heading", 0x7800),
        ("gfx_18b_win_special_heading", 0x8000),
        ("gfx_20_lose_retry_heading", 0x7000),
    ):
        r = rows[rid]
        pals = set()
        for cy in range(r["h"] // 8):
            for cx in range(r["w"] // 8):
                off = tm + (((r["y"] // 8 + cy) * 32) + (r["x"] // 8 + cx)) * 2
                w = res_blk[off] | (res_blk[off + 1] << 8)
                pals.add((w >> 10) & 7)
        assert pals == {5}, f"{rid}: expected uniform palette 5 in rebuilt tilemap, got {pals}"


def test_cat_out_sign_all_four_copies_identical(built_en_rom):
    orig, new, _n, _writes = built_en_rom
    for rel, size in ((0x1A00, 0x80), (0x1C00, 0x80), (0x6820, 0x60), (0x6A20, 0xE0), (0x6C20, 0xE0), (0x6E20, 0x60)):
        c0 = new[0x080000 + rel : 0x080000 + rel + size]
        assert c0 != orig[0x080000 + rel : 0x080000 + rel + size], f"cat sign slice +{rel:04X} unchanged"
        for base in (0x088000, 0x090000, 0x098000):
            assert new[base + rel : base + rel + size] == c0, f"cat sign copy {base:06X}+{rel:04X} differs"


def test_match_hud_digits_preserved(built_en_rom):
    """0FC000 HUD labels & digits ($0A3..$0A8 clouds/frame, $1C0..$1C4 ITEM X, $1D0..$1D9 small count 0-9, $1E0..$1E9/$1F0..$1F9 score 0-9) must stay untouched."""
    orig, new, _n, _writes = built_en_rom
    for lo, hi, label in (
        (0x0A3, 0x0A9, "HUD cloud/frame art"),
        (0x1C0, 0x1C5, "HUD ITEM X label"),
        (0x1D0, 0x1DA, "small HUD digits"),
        (0x1E0, 0x1EA, "large HUD digits top"),
        (0x1F0, 0x1FA, "large HUD digits bottom"),
    ):
        a, b = 0xFC000 + lo * 16, 0xFC000 + hi * 16
        assert new[a:b] == orig[a:b], f"0FC000 {label} (${lo:03X}..${hi - 1:03X}) were overwritten"


def test_rom_only_gfx_matches_ppu_dump_redraws():
    if not ROM.exists():
        pytest.skip("no ROM dump")
    rows = gfx.rows()
    en = gfx.english()
    # Skip only if PPU dumps aren't present (e.g. fresh clone)
    for r in rows.values():
        dump = r["dump"].split(":")[2] if r["dump"].startswith("rom:") else r["dump"]
        if not (ROOT / dump).exists():
            pytest.skip(f"no PPU dump {dump}")
    orig = ROM.read_bytes()
    blocks = {k: lz.decompress(orig, int(k, 16))[0] for k in ("053583", "06BA4E", "063B33")}
    for rid in rows:
        a_out, a_pal, *_ = gfx.redraw(rows[rid], en[rid])
        b_out, b_pal = gfx_import.redraw_from_rom(orig, blocks, rid, en[rid], rows)
        assert a_out == b_out, f"{rid}: ROM-only pixel grid differs from PPU-dump redraw"
        assert a_pal == b_pal, f"{rid}: ROM-only palette grid differs from PPU-dump redraw"


def test_all_lz_reloc_hooks_do_not_swallow_branch_targets():
    if not ROM.exists():
        pytest.skip("no ROM dump")
    dis = subprocess.run(
        [sys.executable, "-X", "utf8", str(Path(SKILL) / "scripts/dis65816.py"), "--m8", "--x8", str(ROM), "009000", "1200"],
        capture_output=True, text=True, check=True,
    )
    forbidden = set(range(0x9047, 0x904F)) | set(range(0x923B, 0x9243)) | set(range(0x9522, 0x952A))
    for line in dis.stdout.splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        if parts[3] in ("BRA", "BNE", "BEQ", "BCS", "BCC", "BMI", "BPL", "BVC", "BVS", "JMP", "JSR"):
            for tok in parts[4:]:
                if tok.startswith("$") and len(tok) == 5:
                    try:
                        tgt = int(tok[1:], 16)
                    except ValueError:
                        continue
                    assert tgt not in forbidden, f"branch/call lands inside LZ reloc hook: {line}"
