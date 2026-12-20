"""Extract all tile-drawn text, OAM record lists, tile-string lists, and graphics-text metadata
from the original ROM into script/*.json, with exact byte-for-byte roundtrip encode/decode.

    python -X utf8 tools/extract.py [--force] [--rom ROM] [--out SCRIPT_DIR]

Never clobbers existing English translations in script/*.json unless --force is passed.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import lz  # noqa: E402

DEFAULT_ROM = ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc"
DEFAULT_OUT = ROOT / "script"


def lorom(cpu_addr: int) -> int:
    return ((cpu_addr & 0x7F0000) >> 1) | (cpu_addr & 0x7FFF)


def cpu_of(file_off: int) -> str:
    bank = file_off >> 15
    addr = 0x8000 | (file_off & 0x7FFF)
    return f"{bank:02X}:{addr:04X}"


def u16(buf: bytes, off: int) -> int:
    return buf[off] | (buf[off + 1] << 8)


def decode_tilemap(buf: bytes, off: int, cols: int, rows: int, stride: int | None = None) -> dict:
    """Decode a cols*rows little-endian 16-bit SNES tilemap (plus optional trailing padding)."""
    data_len = cols * rows * 2
    stride = data_len if stride is None else stride
    if stride < data_len:
        raise ValueError(f"stride {stride} < data_len {data_len}")
    lines = []
    for r in range(rows):
        row_words = [f"{u16(buf, off + (r * cols + c) * 2):04X}" for c in range(cols)]
        lines.append(" ".join(row_words))
    out = {"cols": cols, "rows": rows, "words": lines}
    if stride > data_len:
        out["pad_hex"] = buf[off + data_len : off + stride].hex(" ")
    return out


def encode_tilemap(entry: dict) -> bytes:
    """Re-encode a tilemap entry back to its exact ROM bytes."""
    cols, rows = entry["cols"], entry["rows"]
    buf = bytearray()
    lines = entry["words"]
    if len(lines) != rows:
        raise ValueError(f"{entry['id']}: expected {rows} word rows, got {len(lines)}")
    for line in lines:
        toks = line.split()
        if len(toks) != cols:
            raise ValueError(f"{entry['id']}: expected {cols} words in row, got {len(toks)}")
        for tok in toks:
            w = int(tok, 16)
            buf.append(w & 0xFF)
            buf.append((w >> 8) & 0xFF)
    if entry.get("pad_hex"):
        buf.extend(bytes.fromhex(entry["pad_hex"]))
    return bytes(buf)


def decode_oam_list(buf: bytes, off: int) -> tuple[list[str], int]:
    """Decode a 0xFF-terminated list of 4-byte OAM records (x, y, tile, attr)."""
    recs = []
    pos = off
    while buf[pos] != 0xFF:
        recs.append(buf[pos : pos + 4].hex(" "))
        pos += 4
    return recs, pos + 1


def encode_oam_list(entry: dict) -> bytes:
    """Re-encode an OAM record list back to its exact ROM bytes (including 0xFF terminator)."""
    buf = bytearray()
    for rec in entry["records"]:
        raw = bytes.fromhex(rec)
        if len(raw) != 4:
            raise ValueError(f"{entry['id']}: expected 4 bytes per OAM record, got {len(raw)}")
        buf.extend(raw)
    buf.append(0xFF)
    return bytes(buf)


def decode_tile_string(buf: bytes, off: int) -> tuple[str, int]:
    """Decode a 0xFF-terminated list of 1-byte tile indices."""
    pos = off
    while buf[pos] != 0xFF:
        pos += 1
    return buf[off:pos].hex(" "), pos + 1


def encode_tile_string(entry: dict) -> bytes:
    """Re-encode a tile-string entry back to its exact ROM bytes (including 0xFF terminator)."""
    return bytes.fromhex(entry["tiles"]) + b"\xff"


def decode_ptr_table(buf: bytes, off: int, count: int) -> list[str]:
    return [f"{u16(buf, off + 2 * i):04X}" for i in range(count)]


def encode_ptr_table(entry: dict) -> bytes:
    buf = bytearray()
    for p in entry["ptrs_raw"]:
        w = int(p, 16)
        buf.append(w & 0xFF)
        buf.append((w >> 8) & 0xFF)
    return bytes(buf)


def encode_entry(entry: dict) -> bytes:
    """Encode any extracted entry back to its exact binary representation."""
    fmt = entry["format"]
    if fmt == "tilemap":
        return encode_tilemap(entry)
    if fmt == "oam_list":
        return encode_oam_list(entry)
    if fmt == "tile_string":
        return encode_tile_string(entry)
    if fmt == "ptr_table":
        return encode_ptr_table(entry)
    if fmt == "raw_data":
        return bytes.fromhex(entry["hex"])
    raise ValueError(f"cannot binary-encode format {fmt!r} for {entry['id']}")


def _ptrs_from(rom: bytes, table_cpu: int, count: int, bank: int) -> dict[int, list[str]]:
    """Map target file offset -> list of 'BB:AAAA[i]' slot labels."""
    base = lorom(table_cpu)
    hits: dict[int, list[str]] = {}
    for i in range(count):
        ptr = u16(rom, base + 2 * i)
        target = lorom((bank << 16) | ptr)
        hits.setdefault(target, []).append(f"{table_cpu >> 16:02X}:{table_cpu & 0xFFFF:04X}[{i}]")
    return hits


def _merge_ptrs(*maps: dict[int, list[str]]) -> dict[int, list[str]]:
    merged: dict[int, list[str]] = {}
    for m in maps:
        for k, v in m.items():
            merged.setdefault(k, []).extend(v)
    return merged


def extract_prompt_box(rom: bytes) -> dict:
    """Bank 04 prompt-box tilemaps: 04:B200..BA7F (17 x 14x4 + 0x10 pad)."""
    ptr_map = _merge_ptrs(
        _ptrs_from(rom, 0x009AEF, 16, 0x04),
        _ptrs_from(rom, 0x009B0F, 16, 0x04),
    )
    meta = [
        ("prompt_01_turn_p1", "{cat1} のばんだよ!", "Turn banner (blue cat / P1)"),
        ("prompt_02_turn_p2", "{cat2} のばんだよ!", "Turn banner (pink cat / P2)"),
        ("prompt_03_can_call", "マークによべるよ", "Valid mark space prompt"),
        ("prompt_04_cant_call", "そこはよべないヨ", "Invalid mark space prompt"),
        ("prompt_05_press_a_decide", "Ⓐできめて!", "Press A to choose (with rabbit)"),
        ("prompt_06_pass_p1", "{cat1} はパスだよ!", "Pass notice (blue cat / P1)"),
        ("prompt_07_pass_p2", "{cat2} はパスだよ!", "Pass notice (pink cat / P2)"),
        ("prompt_08_next_battle", "つぎはバトルだ!", "Battle starting notice"),
        ("prompt_09_glowing_cat_battle", "ひかってる\\nネコにバトル", "Choose glowing cat to battle"),
        ("prompt_10_cant_do_there", "そこはできないヨ", "Invalid action target"),
        ("prompt_11_cant_battle", "バトルできないヨ", "Cannot battle here"),
        ("prompt_12_roulette_decide", "Ⓐできめて!", "Press A to decide (no rabbit)"),
        ("prompt_13_no_items", "アイテムを\\nもってないヨ!", "No items held"),
        ("prompt_14_cant_use_item", "アイテムは\\nつかえないヨ!", "Item cannot be used"),
        ("prompt_15_press_a_roulette", "Ⓐだよ!!", "First-move roulette prompt (shared by msg 13 & 14)"),
        ("prompt_16_win_p1", "{cat1} の かち!", "Match/round win prompt (blue cat / P1)"),
        ("prompt_17_win_p2", "{cat2} の かち!", "Match/round win prompt (pink cat / P2)"),
    ]
    entries = []
    start = lorom(0x04B200)
    for i, (eid, jp, note) in enumerate(meta):
        off = start + i * 0x80
        tm = decode_tilemap(rom, off, 14, 4, stride=0x80)
        entries.append({
            "id": eid,
            "addr": cpu_of(off),
            "file_off": f"{off:06X}",
            "format": "tilemap",
            "box": "prompt_box",
            "ptrs": ptr_map.get(off, []),
            "jp": jp,
            "en": "",
            "notes": note,
            **tm,
        })
    return {
        "source": "rom",
        "ranges": [{"start": f"{start:06X}", "end": f"{start + 17 * 0x80:06X}", "cpu": "04:B200..BA7F"}],
        "entries": entries,
    }


def extract_top_box(rom: bytes) -> dict:
    """Bank 01 item/top-box tilemaps: 01:8558..8B47 (11 x 14x4 + 7 x 4x2)."""
    ptr_map = _merge_ptrs(
        _ptrs_from(rom, 0x009B2F, 4, 0x01),
        _ptrs_from(rom, 0x009B37, 4, 0x01),
        _ptrs_from(rom, 0x009B3F, 6, 0x01),
        _ptrs_from(rom, 0x009B4B, 7, 0x01),
    )
    box_meta = [
        ("topbox_01_got_item_p1", "{cat1} は {item} を\\nてにいれた!", "Item pickup message (blue cat / P1; item name inserted at +$60)"),
        ("topbox_02_got_item_p2", "{cat2} は {item} を\\nてにいれた!", "Item pickup message (pink cat / P2; item name inserted at +$60)"),
        ("topbox_03_which_cat", "どのネコにつかう?", "Item target prompt"),
        ("topbox_04_cant_use_there", "そこには\\nつかえないヨ!", "Cannot use item on that target"),
        ("topbox_05_cant_use_now", "いまは\\nつかえないヨ!", "Cannot use item right now"),
        ("topbox_06_desc_bonito", "【かつおぶし】\\nネコをおこしたり\\nネコをよびもどす", "Item description 0 (Dried Bonito)"),
        ("topbox_07_desc_superball", "【スーパーボール】\\nネコを\\nあそびにいかせる", "Item description 1 (Super Ball)"),
        ("topbox_08_desc_mat", "【ふわふわマット】\\nネコをねむらせる", "Item description 2 (Fluffy Mat)"),
        ("topbox_09_desc_fishbone", "【さかなのほね】\\nバトルを\\nされなくなる", "Item description 3 (Fish Bone)"),
        ("topbox_10_desc_catfood", "【ネコかん】\\nバトルに\\nぜったいかてる", "Item description 4 (Cat Food)"),
        ("topbox_11_desc_catnip", "【マタタビ】\\nあいてのネコを\\nなかまにする", "Item description 5 (Catnip)"),
    ]
    item_meta = [
        ("item_name_01_bonito", "かつお\\nぶし", "Item pickup name 1 (Dried Bonito)"),
        ("item_name_02_superball", "スーパー\\nボール", "Item pickup name 2 (Super Ball)"),
        ("item_name_03_mat", "ふわふわ\\nマット", "Item pickup name 3 (Fluffy Mat)"),
        ("item_name_04_fishbone", "さかなの\\nほね", "Item pickup name 4 (Fish Bone)"),
        ("item_name_05_catfood", "ネコかん", "Item pickup name 5 (Cat Food)"),
        ("item_name_06_catnip", "マタタビ", "Item pickup name 6 (Catnip)"),
        ("item_name_07_bellcollar", "スズつき\\nくびわ", "Item pickup name 7 (Bell Collar)"),
    ]
    entries = []
    base = lorom(0x018558)
    for i, (eid, jp, note) in enumerate(box_meta):
        off = base + i * 0x80
        tm = decode_tilemap(rom, off, 14, 4, stride=0x80)
        entries.append({
            "id": eid,
            "addr": cpu_of(off),
            "file_off": f"{off:06X}",
            "format": "tilemap",
            "box": "top_box",
            "ptrs": ptr_map.get(off, []),
            "jp": jp,
            "en": "",
            "notes": note,
            **tm,
        })
    item_base = lorom(0x018AD8)
    for i, (eid, jp, note) in enumerate(item_meta):
        off = item_base + i * 0x10
        tm = decode_tilemap(rom, off, 4, 2, stride=0x10)
        entries.append({
            "id": eid,
            "addr": cpu_of(off),
            "file_off": f"{off:06X}",
            "format": "tilemap",
            "box": "item_name",
            "ptrs": ptr_map.get(off, []),
            "jp": jp,
            "en": "",
            "notes": note,
            **tm,
        })
    return {
        "source": "rom",
        "ranges": [{"start": f"{base:06X}", "end": f"{item_base + 7 * 0x10:06X}", "cpu": "01:8558..8B47"}],
        "entries": entries,
    }


def extract_match_ui(rom: bytes) -> dict:
    """Match/battle/pause/HUD tilemaps across banks 01, 03, 04 (covering contiguous subranges)."""
    ptr_01 = _merge_ptrs(
        _ptrs_from(rom, 0x019218, 8, 0x01),
        _ptrs_from(rom, 0x019228, 2, 0x01),
    )
    entries = []

    # 1. Bank 01: 01:8000..8557 (tiles cleanly with 01:8558..8B47)
    o = lorom(0x018000)
    entries.append({
        "id": "banner_win", "addr": "01:8000", "file_off": f"{o:06X}", "format": "tilemap",
        "box": "result_banner", "ptrs": ["00:FB2B/FB37"], "jp": "{cat}のかち", "en": "",
        "notes": "Set result banner (win; DMA'd to VRAM $1960)",
        **decode_tilemap(rom, o, 32, 6),
    })
    o = lorom(0x018180)
    entries.append({
        "id": "banner_draw", "addr": "01:8180", "file_off": f"{o:06X}", "format": "tilemap",
        "box": "result_banner", "ptrs": ["00:FB43"], "jp": "ひきわけ", "en": "",
        "notes": "Set result banner (draw; DMA'd to VRAM $1960)",
        **decode_tilemap(rom, o, 32, 6),
    })
    o = lorom(0x018300)
    entries.append({
        "id": "data_01_8300_pal", "addr": "01:8300", "file_off": f"{o:06X}", "format": "raw_data",
        "non_text": True, "box": "data", "ptrs": ["00:C5D0", "00:C5EA"], "jp": "", "en": "",
        "notes": "Set-end winner palette bytes ($18 bytes)",
        "hex": rom[o : o + 0x18].hex(" "),
    })
    for i, (eid, jp, note) in enumerate([
        ("hud_side_blue", "あおネコ", "First-move roulette side label (blue cat)"),
        ("hud_side_red", "あかネコ", "First-move roulette side label (red cat)"),
    ]):
        o = lorom(0x018318 + i * 0x20)
        entries.append({
            "id": eid, "addr": cpu_of(o), "file_off": f"{o:06X}", "format": "tilemap",
            "box": "hud_side", "ptrs": ptr_01.get(o, []), "jp": jp, "en": "", "notes": note,
            **decode_tilemap(rom, o, 8, 2),
        })
    battle_bubbles = [
        ("battle_bubble_01_choose", "ⓍⓎⒷを\\nえらんで!", "Battle prompt: choose X/Y/B"),
        ("battle_bubble_02_ready", "せーの!!", "Battle countdown: Ready..."),
        ("battle_bubble_03_go", "せーの!!\\nバトル!!", "Battle start: Battle!!"),
        ("battle_bubble_04_win_p1", "{cat1} の かち!", "Battle round win (blue cat / P1)"),
        ("battle_bubble_05_win_p2", "{cat2} の かち!", "Battle round win (pink cat / P2)"),
        ("battle_bubble_06_victory_p1", "{cat1} の\\nしょうり!", "Battle final victory (blue cat / P1)"),
        ("battle_bubble_07_victory_p2", "{cat2} の\\nしょうり!", "Battle final victory (pink cat / P2)"),
        ("battle_bubble_08_draw", "ひきわけ!\\nもういっかい", "Battle tie: rematch!"),
    ]
    for i, (eid, jp, note) in enumerate(battle_bubbles):
        o = lorom(0x018358 + i * 0x40)
        entries.append({
            "id": eid, "addr": cpu_of(o), "file_off": f"{o:06X}", "format": "tilemap",
            "box": "battle_bubble", "ptrs": ptr_01.get(o, []), "jp": jp, "en": "", "notes": note,
            **decode_tilemap(rom, o, 8, 4),
        })

    # 2. Bank 03: 03:A000..A431
    o = lorom(0x03A000)
    entries.append({
        "id": "pause_box", "addr": "03:A000", "file_off": f"{o:06X}", "format": "tilemap",
        "box": "pause_box", "ptrs": ["00:F693"], "jp": "PAUSE", "en": "PAUSE",
        "notes": "Pause overlay box (32x4, already English)",
        **decode_tilemap(rom, o, 32, 4),
    })
    o = lorom(0x03A100)
    entries.append({
        "id": "quit_box", "addr": "03:A100", "file_off": f"{o:06X}", "format": "tilemap",
        "box": "quit_box", "ptrs": ["00:F6A4"], "jp": "ゲームをやめる?\\nはい いいえ", "en": "",
        "notes": "Select quit confirmation box (32x6)",
        **decode_tilemap(rom, o, 32, 6),
    })
    o = lorom(0x03A280)
    entries.append({
        "id": "data_03_A280_unpause", "addr": "03:A280", "file_off": f"{o:06X}", "format": "raw_data",
        "non_text": True, "box": "data", "ptrs": ["00:F703"], "jp": "", "en": "",
        "notes": "Unpause BG3 blank restore tilemap (32x6)",
        "hex": rom[o : o + 0x180].hex(" "),
    })
    o = lorom(0x03A400)
    entries.append({
        "id": "data_03_A400_pal", "addr": "03:A400", "file_off": f"{o:06X}", "format": "raw_data",
        "non_text": True, "box": "data", "ptrs": [], "jp": "", "en": "",
        "notes": "Palette block before stage plate pointer table ($20 bytes)",
        "hex": rom[o : o + 0x20].hex(" "),
    })
    o = lorom(0x03A420)
    entries.append({
        "id": "data_03_A420_stage_ptrs", "addr": "03:A420", "file_off": f"{o:06X}", "format": "ptr_table",
        "non_text": True, "box": "data", "ptrs": ["00:B078"], "jp": "", "en": "",
        "notes": "9 pointers into block 06BA4E ($7F:7400..7880)",
        "ptrs_raw": decode_ptr_table(rom, o, 9),
    })

    # 3. Bank 04: 04:A7B0..A96F (battle command menu + speech bubble frame)
    o = lorom(0x04A7B0)
    entries.append({
        "id": "battle_menu", "addr": "04:A7B0", "file_off": f"{o:06X}", "format": "tilemap",
        "box": "battle_menu", "ptrs": ["00:FE3F"], "jp": "Ⓧねこパンチ\\nⓎねこキック\\nⒷねこっとび", "en": "",
        "notes": "Battle BG3 top 7 rows: speech bubble frame + X/Y/B move list",
        **decode_tilemap(rom, o, 32, 7),
    })

    # 4. Bank 04: 04:BA80..BED1 (stage anims + HUD mode + TIME clock)
    o = lorom(0x04BA80)
    entries.append({
        "id": "data_04_BA80_stage_anim", "addr": "04:BA80", "file_off": f"{o:06X}", "format": "raw_data",
        "non_text": True, "box": "data", "ptrs": ["00:E473", "00:E4C4"], "jp": "", "en": "",
        "notes": "8 stage BG animation tilemaps + 9-entry pointer table at 04:BC80 ($212 bytes)",
        "hex": rom[o : o + 0x212].hex(" "),
    })
    for i, (eid, jp, note) in enumerate([
        ("hud_mode_set", "セット\\nバトル", "Match HUD mode plate: Set active / Battle dim (00:F0E7)"),
        ("hud_mode_battle", "セット\\nバトル", "Match HUD mode plate: Set dim / Battle active (00:F0D9)"),
    ]):
        o = lorom(0x04BC92 + i * 0x20)
        entries.append({
            "id": eid, "addr": cpu_of(o), "file_off": f"{o:06X}", "format": "tilemap",
            "box": "hud_mode", "ptrs": ["00:F0E7" if i == 0 else "00:F0D9"], "jp": jp, "en": "", "notes": note,
            **decode_tilemap(rom, o, 4, 4),
        })
    o = lorom(0x04BCD2)
    entries.append({
        "id": "data_04_BCD2_clock", "addr": "04:BCD2", "file_off": f"{o:06X}", "format": "raw_data",
        "non_text": True, "box": "data", "ptrs": ["00:E781"], "jp": "", "en": "",
        "notes": "16 TIME clock frame pointers + 16 4x4 TIME clock tilemaps ($220 bytes; TIME graphic in tiles)",
        "hex": rom[o : o + 0x220].hex(" "),
    })

    return {
        "source": "rom",
        "ranges": [
            {"start": f"{lorom(0x018000):06X}", "end": f"{lorom(0x018558):06X}", "cpu": "01:8000..8557"},
            {"start": f"{lorom(0x03A000):06X}", "end": f"{lorom(0x03A432):06X}", "cpu": "03:A000..A431"},
            {"start": f"{lorom(0x04A7B0):06X}", "end": f"{lorom(0x04A970):06X}", "cpu": "04:A7B0..A96F"},
            {"start": f"{lorom(0x04BA80):06X}", "end": f"{lorom(0x04BEF2):06X}", "cpu": "04:BA80..BEF1"},
        ],
        "entries": entries,
    }


def extract_stage_plates(rom: bytes) -> dict:
    """Island map stage plates inside LZ block 06BA4E (+7400..+790F, 9 x 12x6)."""
    blk, _ = lz.decompress(rom, 0x06BA4E)
    ptr_off = lorom(0x03A420)
    ptrs = [u16(rom, ptr_off + 2 * i) for i in range(9)]
    names = [
        ("stage_plate_1", "ステージ 1\\nやねのうえ", "Stage 1 plate (Rooftop)"),
        ("stage_plate_2", "ステージ 2\\nこうえん", "Stage 2 plate (Park)"),
        ("stage_plate_3", "ステージ 3\\nきりかぶ", "Stage 3 plate (Tree Stump)"),
        ("stage_plate_4", "ステージ 4\\nいかだ", "Stage 4 plate (Raft)"),
        ("stage_plate_5", "ステージ 5\\nかだん", "Stage 5 plate (Flower Bed)"),
        ("stage_plate_6", "ステージ 6\\nはすいけ", "Stage 6 plate (Lotus Pond)"),
        ("stage_plate_7", "ステージ 7\\nけいこく", "Stage 7 plate (Valley)"),
        ("stage_plate_8", "ステージ 8\\nおしろ", "Stage 8 plate (Castle)"),
        ("stage_plate_9", "スペシャル ステージ\\nかめのうえ", "Final stage plate (Turtle Back)"),
    ]
    entries = []
    for i, ((eid, jp, note), p) in enumerate(zip(names, ptrs)):
        tm = decode_tilemap(blk, p, 12, 6)
        entries.append({
            "id": eid,
            "addr": f"block:06BA4E+{p:04X}",
            "file_off": f"06BA4E+{p:04X}",
            "format": "tilemap",
            "box": "stage_plate",
            "ptrs": [f"03:A420[{i}]"],
            "jp": jp,
            "en": "",
            "notes": note,
            **tm,
        })
    return {
        "source": "block:06BA4E",
        "ranges": [{"start": "7400", "end": "7910", "block": "06BA4E"}],
        "entries": entries,
    }


def extract_oam_lists(rom: bytes) -> dict:
    """Bank 0F OAM record lists and 8x8 tile-string lists: 0F:BD24..C236."""
    ptrs_breed = _ptrs_from(rom, 0x0FBE14, 4, 0x0F)
    ptrs_opt_desc = _ptrs_from(rom, 0x0FBE7C, 5, 0x0F)
    ptrs_opt_sub = _ptrs_from(rom, 0x0FBE86, 5, 0x0F)
    ptrs_tstr = _ptrs_from(rom, 0x0FC1D9, 19, 0x0F)
    all_ptrs = _merge_ptrs(ptrs_breed, ptrs_opt_desc, ptrs_opt_sub, ptrs_tstr)

    # Direct bank-00 callers of OAM lists
    direct = {
        lorom(0x0FBD24): ["00:B1E3"],
        lorom(0x0FBD4D): ["00:B1FE(main)"],
        lorom(0x0FBDAE): ["00:B1FE(start)"],
        lorom(0x0FBDE3): ["00:B156"],
        lorom(0x0FC0D1): ["00:B4AA"],
        lorom(0x0FC152): ["00:B64C"],
        lorom(0x0FC17B): ["00:B552"],
        lorom(0x0FC1B8): ["00:B507"],
    }

    oam_meta = {
        0x0FBD24: ("oam_plaza_title", "oam_plaza_title", "ひろば", "Plaza sign heading (16x16)"),
        0x0FBD4D: ("oam_plaza_main", "oam_plaza_menu", "ひとりであさにゃん\\nふたりであさにゃん\\nいろいろかえてみる", "Plaza main menu (16x16)"),
        0x0FBDAE: ("oam_plaza_start", "oam_plaza_menu", "ゲームをはじめる\\nパスワード", "Plaza start submenu (16x16)"),
        0x0FBDE3: ("oam_cats_heading", "oam_cats_heading", "どのねこであそぶ?", "Cat select heading + arrows (16x16)"),
        0x0FBE1C: ("oam_breed_amesho", "oam_cat_breed", "アメショー", "Cat breed 1: American Shorthair + pattern (16x16)"),
        0x0FBE39: ("oam_breed_abi", "oam_cat_breed", "アビ", "Cat breed 2: Abyssinian + pattern (16x16)"),
        0x0FBE4E: ("oam_breed_mike", "oam_cat_breed", "ミケ", "Cat breed 3: Calico + pattern (16x16)"),
        0x0FBE63: ("oam_breed_persha", "oam_cat_breed", "ペルシャ", "Cat breed 4: Persian + pattern (16x16)"),
        0x0FBE90: ("oam_opt_desc_order", "oam_opt_desc", "さいしょにいるねこの\\nならびかたをきめます", "Options desc: cat formation (16x16)"),
        0x0FBEE1: ("oam_opt_empty", "oam_opt_desc", "", "Empty OAM list shared by options rows without text"),
        0x0FBEE2: ("oam_opt_desc_com", "oam_opt_desc", "COMレベル、おんがく、\\nアニメのへんこうをします", "Options desc: COM/sound/anim (16x16)"),
        0x0FBF43: ("oam_opt_sub_com", "oam_opt_sub", "レベル\\nおんがく\\nバトルアニメ", "Options preview sublabels: COM (8x8)"),
        0x0FBF78: ("oam_opt_desc_rules", "oam_opt_desc", "バトル、あそびにいく、ねる\\nなどのせっていをします", "Options desc: rules (16x16)"),
        0x0FBFD9: ("oam_opt_sub_rules", "oam_opt_sub", "さきにプレイ\\nバトル\\nあそび・ねる", "Options preview sublabels: rules (8x8)"),
        0x0FC016: ("oam_opt_desc_breed_unused", "oam_opt_desc", "ゲームでつかうねこの\\nしゅるいをきめます", "Unused options desc: cat breed (16x16)"),
        0x0FC063: ("oam_opt_desc_solo", "oam_opt_desc", "ひとりであそぶときの\\nせっていをします", "Options desc: 1P settings (16x16)"),
        0x0FC0AC: ("oam_opt_desc_return", "oam_opt_desc", "ひろばにもどります", "Options desc: return to plaza (16x16)"),
        0x0FC0D1: ("data_0F_C0D1_opt_boxes", "data", "", "Options edit checkbox/cursor sprites (non-text)"),
        0x0FC152: ("oam_opt_edit_com", "oam_opt_label", "レベル\\nおんがく\\nアニメ", "Options edit heading: COM/music/anim (16x16)"),
        0x0FC17B: ("oam_opt_edit_rules", "oam_opt_label", "さきにプレイ\\nバトル\\nあそび・ねる", "Options edit heading: rules (16x16)"),
        0x0FC1B8: ("oam_opt_edit_solo", "oam_opt_label", "じぶんはどっち?", "Options edit heading: which side? (16x16)"),
    }
    tstr_meta = {
        0x0FC1FF: ("opt_val_normal", "ふつう", "Option value: Normal (formation / COM level)"),
        0x0FC203: ("opt_val_spotted", "まだら", "Option value: Spotted (formation)"),
        0x0FC207: ("opt_val_smart", "おりこう", "Option value: Smart (COM level)"),
        0x0FC20C: ("opt_val_genius", "てんさい", "Option value: Genius (COM level)"),
        0x0FC211: ("opt_val_listen", "きく", "Option value: On / Listen (music)"),
        0x0FC215: ("opt_val_mute", "きかない", "Option value: Off / Mute (music)"),
        0x0FC21A: ("opt_val_watch", "みる", "Option value: On / Watch (battle anim)"),
        0x0FC21E: ("opt_val_skip", "みない", "Option value: Off / Skip (battle anim)"),
        0x0FC222: ("opt_val_do", "する", "Option value: Yes / On (battle / play&sleep)"),
        0x0FC226: ("opt_val_dont", "しない", "Option value: No / Off (battle / play&sleep)"),
        0x0FC22A: ("opt_val_random", "ランダム", "Option value: Random (first player / color)"),
        0x0FC22F: ("opt_val_blue", "あお", "Option value: Blue (1P color)"),
        0x0FC233: ("opt_val_red", "あか", "Option value: Red (1P color)"),
    }

    entries = []
    pos = lorom(0x0FBD24)
    end = lorom(0x0FC237)
    while pos < end:
        cpu = 0x0F8000 | (pos & 0x7FFF)
        if cpu == 0x0FBE14:
            entries.append({
                "id": "data_0F_BE14_ptrs", "addr": "0F:BE14", "file_off": f"{pos:06X}", "format": "ptr_table",
                "non_text": True, "box": "data", "ptrs": ["00:B1.."], "jp": "", "en": "",
                "notes": "4 pointers to cat breed OAM lists",
                "ptrs_raw": decode_ptr_table(rom, pos, 4),
            })
            pos += 8
            continue
        if cpu == 0x0FBE7C:
            entries.append({
                "id": "data_0F_BE7C_ptrs", "addr": "0F:BE7C", "file_off": f"{pos:06X}", "format": "ptr_table",
                "non_text": True, "box": "data", "ptrs": ["00:B328", "00:B33C"], "jp": "", "en": "",
                "notes": "10 pointers (5 desc + 5 subheader) to options OAM lists",
                "ptrs_raw": decode_ptr_table(rom, pos, 10),
            })
            pos += 20
            continue
        if cpu == 0x0FC1D9:
            entries.append({
                "id": "data_0F_C1D9_ptrs", "addr": "0F:C1D9", "file_off": f"{pos:06X}", "format": "ptr_table",
                "non_text": True, "box": "data", "ptrs": ["00:B400..B6F0"], "jp": "", "en": "",
                "notes": "19 pointers to 8x8 option value tile-strings",
                "ptrs_raw": decode_ptr_table(rom, pos, 19),
            })
            pos += 38
            continue
        if cpu >= 0x0FC1FF:
            tiles_hex, next_pos = decode_tile_string(rom, pos)
            eid, jp, note = tstr_meta[cpu]
            entries.append({
                "id": eid,
                "addr": f"0F:{cpu & 0xFFFF:04X}",
                "file_off": f"{pos:06X}",
                "format": "tile_string",
                "box": "tile_str_opt",
                "ptrs": all_ptrs.get(pos, []),
                "jp": jp,
                "en": "",
                "notes": note,
                "tiles": tiles_hex,
            })
            pos = next_pos
            continue
        recs, next_pos = decode_oam_list(rom, pos)
        eid, box, jp, note = oam_meta[cpu]
        item = {
            "id": eid,
            "addr": f"0F:{cpu & 0xFFFF:04X}",
            "file_off": f"{pos:06X}",
            "format": "oam_list",
            "box": box,
            "ptrs": direct.get(pos, []) + all_ptrs.get(pos, []),
            "jp": jp,
            "en": "",
            "notes": note,
            "records": recs,
        }
        if box == "data":
            item["non_text"] = True
        entries.append(item)
        pos = next_pos

    return {
        "source": "rom",
        "ranges": [{"start": f"{lorom(0x0FBD24):06X}", "end": f"{end:06X}", "cpu": "0F:BD24..C236"}],
        "entries": entries,
    }


def extract_graphics_text() -> dict:
    """Pre-drawn BG/OBJ graphics text (docs/re/graphics.md G1-G24 + plaza graffiti)."""
    rows = [
        ("gfx_01_title_logo", "rom:04CD71", "gfx_title", "あさめしまえにゃんこ", "", "G1: Title logo (BG, raw bank 09; keep/translate per D5)"),
        ("gfx_02_title_prompt", "rom:04F000", "gfx_title_prompt", "スタートボタンをおして!!", "", "G2: Title prompt (BG, raw bank 09)"),
        ("gfx_03_plaza_graffiti", "block:053583+2800", "gfx_plaza_bg", "デスにゃんこ", "", "Plaza/cats/password BG2 fence graffiti (LZ 053583)"),
        ("gfx_04_opt_heading", "block:053583+2000", "gfx_opt_heading", "いろいろえらんでネ!!", "", "G7: Options heading on BG1 (LZ 053583)"),
        ("gfx_05_opt_btn_order", "block:053583+2000", "gfx_opt_btn", "ねこのならび", "", "G8: Options button 1 on BG1 (LZ 053583)"),
        ("gfx_06_opt_btn_rules", "block:053583+2000", "gfx_opt_btn", "ルール", "", "G8: Options button 2 on BG1 (LZ 053583)"),
        ("gfx_07_opt_btn_com", "block:053583+2000", "gfx_opt_btn", "コンピューター", "", "G8: Options button 3 on BG1 (LZ 053583)"),
        ("gfx_08_opt_btn_solo", "block:053583+2000", "gfx_opt_btn", "ひとりであそぶ", "", "G8: Options button 4 on BG1 (LZ 053583)"),
        ("gfx_09_opt_btn_return", "block:053583+2000", "gfx_opt_btn", "ひろばにもどる", "", "G8: Options button 5 on BG1 (LZ 053583)"),
        ("gfx_10_map_banner", "block:06BA4E+6000", "gfx_map_banner", "ブレックファウス島", "", "G10: Island map banner on BG1 (LZ 06BA4E)"),
        ("gfx_11_hud_first_move", "rom:0FC000", "gfx_match_hud", "せんこうは", "", "G13: First-move roulette heading (BG3 2bpp)"),
        ("gfx_12_hud_blue", "rom:0FC000", "gfx_match_hud", "あお", "", "G15: Match HUD left label (BG3 2bpp)"),
        ("gfx_13_hud_red", "rom:0FC000", "gfx_match_hud", "あか", "", "G15: Match HUD right label (BG3 2bpp)"),
        ("gfx_14_hud_time", "rom:0FC000", "gfx_match_hud", "TIME", "TIME", "G15: Match HUD clock label (already English)"),
        ("gfx_15_hud_point", "rom:0FC000", "gfx_match_hud", "POINT", "POINT", "G15: Match HUD score label (already English)"),
        ("gfx_16_hud_item", "rom:0FC000", "gfx_match_hud", "ITEM", "ITEM", "G16: Match HUD item label (already English)"),
        ("gfx_17_cat_out_sign", "rom:080000", "gfx_cat_prop", "外出中", "", "G19: Cat sprite prop sign (4 copies: 080000, 088000, 090000, 098000)"),
        ("gfx_18_win_next_heading", "block:063B33+7800", "gfx_result_heading", "つぎも ガンバレ!", "", "G20: 1P win screen heading on BG1 (LZ 063B33)"),
        ("gfx_19_password_heading", "block:063B33+6800", "gfx_password_heading", "パスワード だよ!!", "", "G20: Password wooden sign heading on BG2 (LZ 063B33)"),
        ("gfx_20_lose_retry_heading", "block:063B33+7000", "gfx_result_heading", "もういっかい\\nチャレンジする?", "", "G20: 1P lose screen heading on BG1 (LZ 063B33)"),
        ("gfx_21_lose_btn_retry", "block:063B33+7000", "gfx_result_btn", "もういっかい", "", "G20: Lose screen Retry button on BG1 (LZ 063B33)"),
        ("gfx_22_lose_btn_quit", "block:063B33+7000", "gfx_result_btn", "やめる", "", "G20: Lose screen Quit button on BG1 (LZ 063B33)"),
        ("gfx_23_copyright_aps", "rom:047751", "gfx_copyright", "© A.P.S.・J-FORCE", "© A.P.S. · J-FORCE", "G23: Copyright line 1 (already English/Latin)"),
        ("gfx_24_copyright_zamuse", "rom:047751", "gfx_copyright", "© ZAMUSE 1994", "© ZAMUSE 1994", "G23: Copyright line 2 (already English/Latin)"),
        ("gfx_25_logos", "block:00B954", "gfx_logos", "ZAMUSE / J-FORCE", "ZAMUSE / J-FORCE", "G24: Boot logos (already English/Latin)"),
    ]
    entries = []
    for eid, addr, box, jp, en, note in rows:
        entries.append({
            "id": eid,
            "addr": addr,
            "file_off": addr,
            "format": "graphics",
            "box": box,
            "jp": jp,
            "en": en,
            "notes": note,
        })
    return {"source": "graphics_survey", "ranges": [], "entries": entries}


def extract_all(rom: bytes) -> dict[str, dict]:
    return {
        "prompt_box.json": extract_prompt_box(rom),
        "top_box.json": extract_top_box(rom),
        "match_ui.json": extract_match_ui(rom),
        "stage_plates.json": extract_stage_plates(rom),
        "oam_lists.json": extract_oam_lists(rom),
        "graphics_text.json": extract_graphics_text(),
    }


def reconstruct_ranges(rom: bytes, docs: dict[str, dict]) -> list[tuple[str, bytes, bytes]]:
    """Reassemble every binary range from the extracted docs and return [(label, expected, rebuilt)]."""
    blk_map, _ = lz.decompress(rom, 0x06BA4E)
    results = []
    for fname, doc in docs.items():
        if not doc.get("ranges"):
            continue
        by_range = []
        entries = doc["entries"]
        for r in doc["ranges"]:
            if "block" in r:
                s, e = int(r["start"], 16), int(r["end"], 16)
                orig = blk_map[s:e]
                part = b"".join(encode_entry(ent) for ent in entries)
                results.append((f"{fname}:{r['block']}+{r['start']}..{r['end']}", orig, part))
            else:
                s, e = int(r["start"], 16), int(r["end"], 16)
                orig = rom[s:e]
                part_entries = [
                    ent for ent in entries
                    if s <= int(ent["file_off"], 16) < e
                ]
                part_entries.sort(key=lambda ent: int(ent["file_off"], 16))
                part = b"".join(encode_entry(ent) for ent in part_entries)
                results.append((f"{fname}:{r['cpu']}", orig, part))
    return results


def write_scripts(rom_path: Path = DEFAULT_ROM, out_dir: Path = DEFAULT_OUT, force: bool = False) -> dict[str, dict]:
    rom = rom_path.read_bytes()
    docs = extract_all(rom)
    out_dir.mkdir(parents=True, exist_ok=True)
    for fname, doc in docs.items():
        p = out_dir / fname
        if p.exists() and not force:
            old = json.loads(p.read_text(encoding="utf-8"))
            old_en = {e["id"]: e.get("en", "") for e in old.get("entries", []) if e.get("en")}
            if old_en:
                for e in doc["entries"]:
                    if e["id"] in old_en and not e.get("en"):
                        e["en"] = old_en[e["id"]]
        p.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return docs


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--rom", type=Path, default=DEFAULT_ROM)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--force", action="store_true", help="overwrite existing en fields")
    args = ap.parse_args(argv)
    docs = write_scripts(args.rom, args.out, force=args.force)
    rom = args.rom.read_bytes()
    for label, orig, rebuilt in reconstruct_ranges(rom, docs):
        if orig != rebuilt:
            sys.exit(f"roundtrip mismatch in {label}: {len(orig)} vs {len(rebuilt)} bytes")
    total = sum(len(d["entries"]) for d in docs.values())
    text_n = sum(1 for d in docs.values() for e in d["entries"] if not e.get("non_text"))
    print(f"extracted {len(docs)} files ({total} entries, {text_n} text) -> {args.out.relative_to(ROOT)} (roundtrip ok)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
