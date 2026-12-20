"""Phase 4 done-when: extract to script/*.json, roundtrip encode(decode(bytes)) == bytes,
full pointer + contiguous range coverage against the original ROM, and non-clobbering dump."""
import json
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import batches  # noqa: E402
import extract  # noqa: E402
import lz  # noqa: E402

ROM = ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc"
SCRIPT = ROOT / "script"


def _load_script_docs():
    return {
        p.name: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(SCRIPT.glob("*.json"))
    }


@pytest.mark.skipif(not ROM.exists(), reason="no ROM dump")
def test_roundtrip_all_ranges_against_original_rom():
    rom = ROM.read_bytes()
    docs = _load_script_docs()
    assert set(docs) == set(extract.extract_all(rom))

    rebuilt_list = extract.reconstruct_ranges(rom, docs)
    assert len(rebuilt_list) == 8
    for label, orig, rebuilt in rebuilt_list:
        assert rebuilt == orig, f"roundtrip mismatch in {label}"


@pytest.mark.skipif(not ROM.exists(), reason="no ROM dump")
def test_pointer_tables_and_contiguous_coverage():
    rom = ROM.read_bytes()
    docs = _load_script_docs()

    by_file_off = {}
    by_cpu = {}
    for fname, doc in docs.items():
        for e in doc["entries"]:
            by_cpu[e["addr"]] = e
            if e.get("format") not in ("graphics",):
                fo = e["file_off"]
                if "+" not in fo:
                    by_file_off[int(fo, 16)] = e

    # Every pointer table entry resolves to an extracted entry
    def check_table(table_cpu, count, bank):
        base = extract.lorom(table_cpu)
        for i in range(count):
            ptr = extract.u16(rom, base + 2 * i)
            target_off = extract.lorom((bank << 16) | ptr)
            assert target_off in by_file_off, f"table {table_cpu:06X}[{i}] -> {bank:02X}:{ptr:04X} not extracted"

    check_table(0x009AEF, 16, 0x04)
    check_table(0x009B0F, 16, 0x04)
    check_table(0x009B2F, 4, 0x01)
    check_table(0x009B37, 4, 0x01)
    check_table(0x009B3F, 6, 0x01)
    check_table(0x009B4B, 7, 0x01)
    check_table(0x019218, 8, 0x01)
    check_table(0x019228, 2, 0x01)
    check_table(0x0FBE14, 4, 0x0F)
    check_table(0x0FBE7C, 5, 0x0F)
    check_table(0x0FBE86, 5, 0x0F)
    check_table(0x0FC1D9, 19, 0x0F)

    # Stage plate pointers into 06BA4E
    blk_map, _ = lz.decompress(rom, 0x06BA4E)
    plate_base = extract.lorom(0x03A420)
    for i in range(9):
        p = extract.u16(rom, plate_base + 2 * i)
        key = f"block:06BA4E+{p:04X}"
        assert key in by_cpu, f"stage plate {i} ({key}) not extracted"
        assert len(extract.encode_entry(by_cpu[key])) == 0x90
        assert blk_map[p : p + 0x90] == extract.encode_entry(by_cpu[key])

    # Every covered ROM range has zero gaps and zero overlaps
    for fname, doc in docs.items():
        for r in doc.get("ranges", []):
            if "block" in r:
                continue
            s, e = int(r["start"], 16), int(r["end"], 16)
            ents = sorted(
                (ent for ent in doc["entries"] if s <= int(ent["file_off"], 16) < e),
                key=lambda ent: int(ent["file_off"], 16),
            )
            pos = s
            for ent in ents:
                off = int(ent["file_off"], 16)
                assert off == pos, f"{fname}: gap/overlap at {off:06X} != {pos:06X}"
                pos += len(extract.encode_entry(ent))
            assert pos == e, f"{fname}: range ended at {pos:06X} != {e:06X}"


@pytest.mark.skipif(not ROM.exists(), reason="no ROM dump")
def test_dump_preserves_existing_english():
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        extract.write_scripts(ROM, out, force=False)
        p = out / "prompt_box.json"
        doc = json.loads(p.read_text(encoding="utf-8"))
        doc["entries"][0]["en"] = "{cat1}'s turn!"
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

        extract.write_scripts(ROM, out, force=False)
        doc2 = json.loads(p.read_text(encoding="utf-8"))
        assert doc2["entries"][0]["en"] == "{cat1}'s turn!"

        extract.write_scripts(ROM, out, force=True)
        doc3 = json.loads(p.read_text(encoding="utf-8"))
        assert doc3["entries"][0]["en"] == ""


def test_script_entries_unique_and_batches_check_passes():
    idx = batches.index()
    assert len(idx) >= 120
    assert batches.main(["check"]) == 0
