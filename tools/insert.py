"""Build-time text, tilemap, OAM list, and font inserter for Asameshimae Nyanko (SNES).

Applies:
  1. 2 MiB LoROM expansion + static engine patch (asm/patch.asm via tools/asar/asar.exe)
  2. Open-licence pixel fonts (tools/fonts.py) into BG3 (0FC000/0FF400/0F0000), map (06BA4E+$5400),
     and Options OBJ (053583+$7000 nb0, 053583+$9000 nb1)
  3. Tilemap / OAM list / tile-string / pre-rendered strip insertion for all script/*.json entries
     (either real `en` translations, or Phase-5 `--marker` mode with `[id]` marker text + glyph torture line)
  4. Recompression of edited LZ blocks (053583 -> bank $21:8000, 06BA4E -> bank $22:8000)

Every ROM write is logged via put() to writes.txt for romdiff.py auditing.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import extract  # noqa: E402
import fonts  # noqa: E402
import gfx_import  # noqa: E402
import lz  # noqa: E402

ASAR = ROOT / "tools" / "asar" / "asar.exe"
PATCH_ASM = ROOT / "asm" / "patch.asm"

# Printable ASCII torture strings (all 95 printable chars + double spaces, split cleanly under 216px & 63 sprites)
TORTURE_PART1 = [
    "!\"#$%&'()*+,-./0123456789",
    ":;<=>?@ABCDEFGHIJKLMNO  ",
]
TORTURE_PART2 = [
    "PQRSTUVWXYZ[\\]^_`abcdefg",
    "hijklmnopqrstuvwxyz{|}~  ",
]

# Fixed bank $20 addresses matching asm/patch.asm
BANK20_BASE = 0x100000
OPT8_WIDTHS_OFF = BANK20_BASE + 0x0040
TBL_BREED_OFF = BANK20_BASE + 0x0100
TBL_OPT_DESC_OFF = BANK20_BASE + 0x0110
TBL_OPT_SUB_OFF = BANK20_BASE + 0x011A
TBL_TSTR_OFF = BANK20_BASE + 0x0130

DIRECT_OAM_SLOTS = {
    "oam_plaza_title": (BANK20_BASE + 0x0200, 0x8200),
    "oam_plaza_main": (BANK20_BASE + 0x0300, 0x8300),
    "oam_plaza_start": (BANK20_BASE + 0x0400, 0x8400),
    "oam_cats_heading": (BANK20_BASE + 0x0500, 0x8500),
    "data_0F_C0D1_opt_boxes": (BANK20_BASE + 0x0600, 0x8600),
    "oam_opt_edit_com": (BANK20_BASE + 0x0700, 0x8700),
    "oam_opt_edit_rules": (BANK20_BASE + 0x0800, 0x8800),
    "oam_opt_edit_solo": (BANK20_BASE + 0x0900, 0x8900),
}
DYN_BANK20_START = 0x9000  # CPU $20:9000..$20:FFFF (28 KB free)

# Original 19-entry pointer order in 0F:C1D9 (verified from script/oam_lists.json)
# Each entry maps to a tile_str_opt entry id
TSTR_ORDER_CPU = [
    0xC1FF, 0xC203,  # +00: Formation (Normal, Spotted)
    0xC1FF, 0xC207, 0xC20C,  # +04: COM level (Normal, Smart, Genius)
    0xC211, 0xC215,  # +0A: Music (Listen, Mute)
    0xC21A, 0xC21E,  # +0E: Battle anim (Watch, Skip)
    0xC22F, 0xC233, 0xC22A, 0xC22A,  # +12: First turn (Blue, Red, Random, Random)
    0xC222, 0xC226,  # +1A: Battle (Do, Don't)
    0xC222, 0xC226,  # +1E: Play/sleep (Do, Don't)
    0xC22F, 0xC233,  # +22: 1P color (Blue, Red)
]

# 053583+$9000 (nb=1) 8x8 ASCII tile map (skips $59 which is the solid square used by Formation preview)
OPT8_CHAR_TO_TILE: dict[str, int] = {}
for _i, _ch in enumerate(fonts.ASCII_CHARS):
    _slot = _i if _i < 0x59 else _i + 1
    OPT8_CHAR_TO_TILE[_ch] = _slot


def put(rom: bytearray, off: int, data: bytes, by: str, orig: bytes, log: list[str]) -> None:
    """Single audited write point for all ROM edits."""
    exp = orig[off : off + len(data)]
    if len(exp) < len(data):
        exp = exp + b"\xff" * (len(data) - len(exp))
    log.append(f"{off:X} {exp.hex()} {data.hex()} {by}")
    rom[off : off + len(data)] = data


def _u16_le(v: int) -> bytes:
    return bytes((v & 0xFF, (v >> 8) & 0xFF))


def _load_scripts(script_dir: Path) -> dict[str, dict]:
    return {
        p.name: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted(script_dir.glob("*.json"))
    }


def _short_marker_id(eid: str) -> str:
    """Compact deterministic marker tag for narrow boxes while still uniquely showing the entry id."""
    prefixes = [
        ("prompt_", "P"),
        ("topbox_", "T"),
        ("item_name_", "I"),
        ("battle_bubble_", "B"),
        ("stage_plate_", "S"),
        ("oam_opt_desc_", "OD"),
        ("oam_opt_sub_", "OS"),
        ("oam_opt_edit_", "OE"),
        ("oam_breed_", "BR"),
        ("oam_plaza_", "PL"),
        ("oam_cats_", "CT"),
        ("opt_val_", "V"),
    ]
    for p, short in prefixes:
        if eid.startswith(p):
            rest = eid[len(p) :]
            num = rest.split("_")[0]
            return f"{short}{num}"
    return eid[:6]


def marker_text_for(entry: dict) -> str:
    """Generate full-box-width marker text for Phase 5 width-gate measurement & ID verification."""
    eid = entry["id"]
    box = entry["box"]
    jp = entry.get("jp", "")
    if not jp:
        return ""
    tag = _short_marker_id(eid)

    if box == "prompt_box":
        # prompt_12 and prompt_15 have no rabbit (12 cols); others have rabbit (10 cols)
        has_cat1 = "{cat1}" in jp
        has_cat2 = "{cat2}" in jp
        has_a = "Ⓐ" in jp
        if eid == "prompt_03_can_call":
            # Torture sample 1 (10x4 = 40 chars covering caps/digits/punct)
            return f"[{tag}]01234\nABCDEFGHIJ\nabcdefghij\n!#$%&'()*+"
        if eid == "prompt_04_cant_call":
            # Torture sample 2 (remaining printable ASCII + double spaces)
            return f"[{tag}]KLMNO\nPQRSTUVWXY\nZ[\\]^_`klm\n{{|}}~  ?@="
        if has_cat1 or has_cat2:
            cat = "{cat1}" if has_cat1 else "{cat2}"
            return f"{cat} [{tag}]ab\ncdefgh12"
        if has_a:
            cols = 10 if eid in ("prompt_12_roulette_decide", "prompt_15_press_a_roulette") else 8
            return f"Ⓐ [{tag}]123456"[: cols + 2] + "\n" + ("1234567890"[:cols])
        return f"[{tag}]12345\n67890abcde\nfghijklmno\npqrstuvwxy"

    if box == "top_box":
        if "{cat1}" in jp or "{cat2}" in jp:
            cat = "{cat1}" if "{cat1}" in jp else "{cat2}"
            return f"{cat} got {{item}}\n[{tag}]1234567"
        if eid.startswith("topbox_06") or eid.startswith("topbox_07") or eid.startswith("topbox_08") or eid.startswith("topbox_09") or eid.startswith("topbox_10") or eid.startswith("topbox_11"):
            # Row 0: 12 cols header; Row 1: 12 cols; Rows 2-3: 10 cols (cols 1-2 = item icon!)
            return f"[{tag}]1234567\n123456789012\n1234567890\nabcdefghij"
        return f"[{tag}]1234567\n123456789012\nabcdefghijkl"

    if box == "item_name":
        # 32x16 px proportional -> 2 lines of ~5 chars
        return f"[{tag}]\nItem"

    if box == "battle_bubble":
        if "Ⓧ" in jp:
            return f"ⓍⓎⒷ\n[{tag}]123\nabcdefgh"
        if "{cat1}" in jp or "{cat2}" in jp:
            cat = "{cat1}" if "{cat1}" in jp else "{cat2}"
            return f"{cat} [{tag}]\n123456"
        return f"[{tag}]123\nabcdefgh"

    if box == "battle_menu":
        return "Ⓧ[BM]M1\nⓎ[BM]M2\nⒷ[BM]M3"

    if box == "hud_side":
        return "BLUE CAT" if eid == "hud_side_blue" else "RED CAT"

    if box == "hud_mode":
        return "SET\nBTL"

    if box == "pause_box":
        return "PAUSE"

    if box == "quit_box":
        return "[QB]Quit game?\nYes\nNo"

    if box == "result_banner":
        return "{cat} [BW]WINS!" if eid == "banner_win" else "[BD]DRAW!"

    if box == "stage_plate":
        n = eid.split("_")[-1]
        return f"STAGE {n}\n[S{n}]StageNm"

    if box == "oam_plaza_title":
        return "[PT]Plaza"

    if box == "oam_plaza_menu":
        if eid == "oam_plaza_main":
            return "[PM1]1P Game\n[PM2]2P Game\n[PM3]Options"
        return "[PS1]New Game\n[PS2]Password"

    if box == "oam_cats_heading":
        return "[CH]Pick Cat!"

    if box == "oam_cat_breed":
        idx = {"oam_breed_amesho": 1, "oam_breed_abi": 2, "oam_breed_mike": 3, "oam_breed_persha": 4}[eid]
        return f"[B{idx}]Cat"

    if box == "oam_opt_desc":
        if eid == "oam_opt_desc_order":
            # Torture half 1 (48 printable ASCII + double spaces)
            return "\n".join(TORTURE_PART1)
        if eid == "oam_opt_desc_return":
            # Torture half 2 (remaining 47 printable ASCII + double spaces)
            return "\n".join(TORTURE_PART2)
        return f"[{tag}] Option desc 1\nLine 2 width 12345"

    if box == "oam_opt_sub":
        if eid == "oam_opt_sub_com":
            return "[OS1]Lvl\n[OS2]BGM\n[OS3]Anim"
        return "[OS4]1st\n[OS5]Btl\n[OS6]Nap"

    if box == "oam_opt_label":
        if eid == "oam_opt_edit_solo":
            return f"[{tag}] Pick side?"
        if eid == "oam_opt_edit_com":
            return "[C1]Lvl\n[C2]BGM\n[C3]Anm"
        return "[R1]First\n[R2]Btl\n[R3]Nap"

    if box == "tile_str_opt":
        # Compact <= 6 chars proportional to fit 36-44 px edit columns
        short_map = {
            "opt_val_normal": "V1Nrm",
            "opt_val_spotted": "V2Spt",
            "opt_val_smart": "V3Smt",
            "opt_val_genius": "V4Gns",
            "opt_val_listen": "V5On",
            "opt_val_mute": "V6Off",
            "opt_val_watch": "V7On",
            "opt_val_skip": "V8Off",
            "opt_val_do": "V9Yes",
            "opt_val_dont": "V10No",
            "opt_val_random": "V11Rnd",
            "opt_val_blue": "V12Bl",
            "opt_val_red": "V13Rd",
        }
        return short_map.get(eid, f"{tag}")

    return f"[{tag}]"


# ---- 1. Match BG3 2bpp helpers (0FC000 / 0FF400 / 0FE800 / 0FF000) ----

def _install_bg3_match_fonts(fc000: bytearray, ff400: bytearray) -> None:
    """Move A-button $163/$164/$173/$174 -> $106/$107/$116/$117 and install 95-glyph 8x8 ASCII
    font into $120..$17E (tile = 0x100 + ord(ch)) in BOTH 0FC000 and 0FF400."""
    # Move 4 tiles of A button before overwriting $120..$17E
    for src_t, dst_t in [(0x163, 0x106), (0x164, 0x107), (0x173, 0x116), (0x174, 0x117)]:
        fc000[dst_t * 16 : (dst_t + 1) * 16] = fc000[src_t * 16 : (src_t + 1) * 16]

    for ch in fonts.ASCII_CHARS:
        code = ord(ch)
        t_idx = 0x100 + code  # $120..$17E
        tile_bytes = fonts.encode_2bpp_tile(
            fonts.glyph_to_pixels(fonts.FONT_8X8_CENTERED[ch], ink=2, bg=0, shadow=3)
        )
        fc000[t_idx * 16 : (t_idx + 1) * 16] = tile_bytes
        ov_idx = t_idx - 0x120  # $00..$5E inside 0FF400
        ff400[ov_idx * 16 : (ov_idx + 1) * 16] = tile_bytes


def _alloc_prompt_icon_strips(
    fc000: bytearray,
    entries: list[dict],
    texts: dict[str, str],
    extra_slots: list[int] | None = None,
) -> dict[str, list[list[int]]]:
    """Pre-render vertically-centred 2-row 8x8 strips into truly unused 0FC000 slots ($101..$103, $110..$113,
    $1C0..$1CF, $1DA..$1DF, plus leftover slots from _install_item_names) — NEVER touching HUD digits
    ($1D0..$1D9 small count digits, $1E0..$1F9 large score digits) or 0FE000 HUD labels ($1EA..$1EF/$1FA..$1FF)."""
    free_slots = (
        [0x0CB]
        + list(range(0x101, 0x104))
        + list(range(0x110, 0x114))
        + [0x191, 0x1A0, 0x1A1, 0x1B0, 0x1B1]
        + list(range(0x1C5, 0x1D0))
        + list(range(0x1DA, 0x1E0))
        + list(extra_slots or [])
    )
    tile_pool: dict[bytes, int] = {}
    blank = bytes(16)
    strips: dict[str, list[list[int]]] = {}

    def pooled(t: bytes) -> int:
        if t == blank:
            return 0
        if t not in tile_pool:
            if len(tile_pool) >= len(free_slots):
                raise ValueError(f"0FC000 prompt strip pool overflow (> {len(free_slots)} unique tiles)")
            idx = free_slots[len(tile_pool)]
            tile_pool[t] = idx
            fc000[idx * 16 : (idx + 1) * 16] = t
        return tile_pool[t]

    for e in entries:
        text = texts[e["id"]]
        if not any(tok in text for tok in ("{cat1}", "{cat2}", "Ⓐ")):
            continue
        clean = text.replace("{cat1}", "").replace("{cat2}", "").replace("Ⓐ", "").lstrip(" ")
        if "\n" in clean.replace("\\n", "\n"):
            continue
        if clean not in strips:
            if clean.startswith("'"):
                pad_l = 0
            elif clean == "passes!":
                pad_l = 5
            elif clean == "wins!":
                pad_l = 0  # preceded by a full blank tile (8 px) in _write_prompt_tilemap
            else:
                pad_l = 2
            pw = pad_l + fonts.measure_px(clean, "8x8")
            n_cols = max(1, (pw + 7) // 8)
            sub = fonts.render_prop_canvas([clean], n_cols * 8 - pad_l, 16, font="8x8", ink=2, bg=0, shadow=3, align="left", valign="center")
            canvas = [[0] * (n_cols * 8) for _ in range(16)]
            for y in range(16):
                canvas[y][pad_l:] = sub[y]
            ts = fonts.canvas_to_tiles(canvas, bpp=2)
            row0 = [(0x2C00 | pooled(ts[c])) if ts[c] != blank else 0x2000 for c in range(n_cols)]
            row1 = [(0x2C00 | pooled(ts[n_cols + c])) if ts[n_cols + c] != blank else 0x2000 for c in range(n_cols)]
            strips[clean] = [row0, row1]
    return strips


def _write_prompt_tilemap(entry: dict, text: str, icon_strips: dict[str, list[list[int]]] | None = None) -> bytes:
    """Render a prompt_box 14x4 tilemap using always-resident 8x8 ASCII ($120..$17E, pal 3)
    and vertically-centred 2-row strips for icon-adjacent lines."""
    # Preserve border and optional rabbit from original words
    orig_rows = [[int(w, 16) for w in row.split()] for row in entry["words"]]
    has_rabbit = (orig_rows[0][1] & 0x3FF) == 0x182
    grid = [[0x2000 for _ in range(14)] for _ in range(4)]
    for r in range(4):
        grid[r][0] = orig_rows[r][0]   # 2190 left border
        grid[r][13] = orig_rows[r][13]  # 6190 right border
        if has_rabbit:
            grid[r][1] = orig_rows[r][1]
            grid[r][2] = orig_rows[r][2]

    left_col = 3 if has_rabbit else 1
    right_col = 12  # inclusive
    inner_w = right_col - left_col + 1

    # Handle {cat1}/{cat2} or Ⓐ inline 16x16 icon at rows 1..2
    cat_pal = None
    has_a = False
    if "{cat1}" in text:
        cat_pal = 4
        text = text.replace("{cat1}", "").lstrip(" ")
    elif "{cat2}" in text:
        cat_pal = 5
        text = text.replace("{cat2}", "").lstrip(" ")
    elif "Ⓐ" in text:
        has_a = True
        text = text.replace("Ⓐ", "").lstrip(" ")

    has_icon = (cat_pal is not None) or has_a
    if has_icon and icon_strips and text in icon_strips:
        strip = icon_strips[text]
        n_cols = len(strip[0])
        gap_cols = 1 if text == "wins!" else 0
        total_w = 2 + gap_cols + n_cols
        if total_w > inner_w:
            raise ValueError(f"{entry['id']} icon+strip too wide ({total_w} > {inner_w}): {text!r}")
        icon_col = left_col + (inner_w - total_w + (1 if has_rabbit else 0)) // 2
        if cat_pal is not None:
            pbits = 0x2000 | (cat_pal << 10)
            grid[1][icon_col] = pbits | 0x104
            grid[1][icon_col + 1] = pbits | 0x105
            grid[2][icon_col] = pbits | 0x114
            grid[2][icon_col + 1] = pbits | 0x115
        else:
            grid[1][icon_col] = 0x2400 | 0x106
            grid[1][icon_col + 1] = 0x2400 | 0x107
            grid[2][icon_col] = 0x2400 | 0x116
            grid[2][icon_col + 1] = 0x2400 | 0x117
        for c in range(n_cols):
            grid[1][icon_col + 2 + gap_cols + c] = strip[0][c]
            grid[2][icon_col + 2 + gap_cols + c] = strip[1][c]
    else:
        if cat_pal is not None:
            pbits = 0x2000 | (cat_pal << 10)
            grid[1][left_col] = pbits | 0x104
            grid[1][left_col + 1] = pbits | 0x105
            grid[2][left_col] = pbits | 0x114
            grid[2][left_col + 1] = pbits | 0x115
            text_left = left_col + 2
        elif has_a:
            grid[1][left_col] = 0x2400 | 0x106
            grid[1][left_col + 1] = 0x2400 | 0x107
            grid[2][left_col] = 0x2400 | 0x116
            grid[2][left_col + 1] = 0x2400 | 0x117
            text_left = left_col + 2
        else:
            text_left = left_col

        raw_lines = text.replace("\\n", "\n").split("\n")
        y0 = 1 if len(raw_lines) <= 2 else 0

        for li, line in enumerate(raw_lines[:4]):
            r = y0 + li
            if r >= 4:
                break
            c_start = text_left if (has_icon and r in (1, 2)) else left_col
            avail = right_col - c_start + 1
            if len(line) > avail:
                raise ValueError(f"{entry['id']} line {li} too wide ({len(line)} > {avail}): {line!r}")
            # Round up when beside rabbit so 9-char lines start at col 4, clear of the rabbit's ear
            pad = (avail - len(line) + (1 if has_rabbit else 0)) // 2
            x = c_start + (pad if not has_icon else 0)
            for ch in line:
                code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                grid[r][x] = 0x2C00 | (0x100 + code)  # pal 3, priority 1
                x += 1

    buf = bytearray()
    for r in range(4):
        for c in range(14):
            buf.extend(_u16_le(grid[r][c]))
    if entry.get("pad_hex"):
        buf.extend(bytes.fromhex(entry["pad_hex"]))
    return bytes(buf)


def _write_topbox_tilemap(entry: dict, text: str) -> bytes:
    """Render a top_box 14x4 tilemap (preserving dynamic item icon / item_name slots)."""
    eid = entry["id"]
    orig_rows = [[int(w, 16) for w in row.split()] for row in entry["words"]]
    grid = [[0x2000 for _ in range(14)] for _ in range(4)]
    for r in range(4):
        grid[r][0] = orig_rows[r][0]
        grid[r][13] = orig_rows[r][13]

    raw_lines = text.replace("\\n", "\n").split("\n")

    if eid in ("topbox_01_got_item_p1", "topbox_02_got_item_p2"):
        # Cols 1-2 rows 0-1: cat icon; cols 3-4: short prefix (e.g. "->");
        # cols 5-6 rows 0-1: dynamic item icon ($00:E399); cols 7-10 rows 0-1: dynamic item_name ($00:E3B0)
        # Rows 2-3 cols 1-12: line 2 (12 cols x 2 rows)
        cat_pal = 4 if eid.endswith("p1") else 5
        pbits = 0x2000 | (cat_pal << 10)
        grid[0][1] = pbits | 0x104
        grid[0][2] = pbits | 0x105
        grid[1][1] = pbits | 0x114
        grid[1][2] = pbits | 0x115
        # Put "got" / short connector on row 0-1 cols 3-4 if present before {item}
        l0 = raw_lines[0].replace("{cat1}", "").replace("{cat2}", "").replace("{item}", "").strip()
        if l0:
            for i, ch in enumerate(l0[:2]):
                code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                grid[0][3 + i] = 0x2C00 | (0x100 + code)
        # Single-line "Got it!" sits on row 3 (bottom row, matching JP てにいれた!) for clean vertical breathing room
        base_r = 3 if len(raw_lines[1:3]) == 1 else 2
        for li, line in enumerate(raw_lines[1:3]):
            if len(line) > 12:
                raise ValueError(f"{eid} line {li+1} > 12 cols: {line!r}")
            x = 1 + (12 - len(line)) // 2
            for ch in line:
                code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                grid[base_r + li][x] = 0x2C00 | (0x100 + code)
                x += 1
    elif eid.startswith("topbox_06") or eid.startswith("topbox_07") or eid.startswith("topbox_08") or eid.startswith("topbox_09") or eid.startswith("topbox_10") or eid.startswith("topbox_11"):
        # Item description: rows 0-1 have 12 cols (1..12, centred so row 1 stays clear of the icon corner & descenders);
        # rows 2-3 have cols 1-2 holding the 16x16 item icon, so leave a 1-tile gap at col 3 (c_start=4, 9 cols).
        for r, line in enumerate(raw_lines[:4]):
            if r < 2:
                c_start, avail = 1, 12
            elif len(line) <= 9:
                c_start, avail = 4, 9
            else:
                c_start, avail = 3, 10
            if len(line) > avail:
                raise ValueError(f"{eid} row {r} > {avail} cols: {line!r}")
            x = c_start + ((avail - len(line)) // 2 if r < 2 else 0)
            for ch in line:
                code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                grid[r][x] = 0x2C00 | (0x100 + code)
                x += 1
    else:
        # topbox_03..05: full 12x4 interior
        y0 = 1 if len(raw_lines) <= 2 else 0
        for li, line in enumerate(raw_lines[:4]):
            r = y0 + li
            if len(line) > 12:
                raise ValueError(f"{eid} row {r} > 12 cols: {line!r}")
            x = 1 + (12 - len(line)) // 2
            for ch in line:
                code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                grid[r][x] = 0x2C00 | (0x100 + code)
                x += 1

    buf = bytearray()
    for r in range(4):
        for c in range(14):
            buf.extend(_u16_le(grid[r][c]))
    if entry.get("pad_hex"):
        buf.extend(bytes.fromhex(entry["pad_hex"]))
    return bytes(buf)


def _install_item_names(
    fc000: bytearray, entries: list[dict], texts: dict[str, str], leftover_out: list[int] | None = None
) -> dict[str, bytes]:
    """Pre-render 7 proportional 32x16 item_name labels into free tiles of 0FC000 outside $120..$17F."""
    free_slots = (
        list(range(0x108, 0x110))
        + list(range(0x118, 0x120))
        + list(range(0x184, 0x190))
        + list(range(0x194, 0x1A0))
        + list(range(0x1A4, 0x1B0))
        + list(range(0x1B4, 0x1BC))
    )  # 60 free tiles, never overwritten by 0FF400 ($120..$17F); $1BC..$1BF are HUD_MODE_CAPS
    tile_map: dict[bytes, int] = {}
    slot_pos = 0
    out_tilemaps: dict[str, bytes] = {}
    blank_tile = bytes(16)

    for e in entries:
        lines = texts[e["id"]].replace("\\n", "\n").split("\n")[:2]
        # 2 px left padding separates every item name from the white item-icon border;
        # valign="top" + line_step=7 leaves 2 px clear above "Got it!" on row 2.
        pad_l = 2 if max(fonts.measure_px(ln, "tiny") for ln in lines) <= 30 else 0
        sub = fonts.render_prop_canvas(
            lines, 32 - pad_l, 16, font="tiny", ink=2, bg=0, shadow=3, align="left",
            valign="top", line_step=8,
        )
        canvas = [[0] * 32 for _ in range(16)]
        for y in range(16):
            canvas[y][pad_l:] = sub[y]
        tiles = fonts.canvas_to_tiles(canvas, bpp=2)
        words = []
        for t in tiles:
            if t == blank_tile:
                words.append(0x2000)
                continue
            if t not in tile_map:
                if slot_pos >= len(free_slots):
                    raise ValueError("0FC000 item_name tile pool overflow (>60 unique tiles)")
                idx = free_slots[slot_pos]
                slot_pos += 1
                tile_map[t] = idx
                fc000[idx * 16 : (idx + 1) * 16] = t
            words.append(0x2C00 | tile_map[t])  # pal 3
        buf = bytearray()
        for w in words:
            buf.extend(_u16_le(w))
        out_tilemaps[e["id"]] = bytes(buf)
    if leftover_out is not None:
        leftover_out.extend(free_slots[slot_pos:])
    return out_tilemaps


def _install_hud_sides(fc000: bytearray, texts: dict[str, str]) -> None:
    """Pre-render hud_side_blue ($0E0..$0E3/$0F0..$0F3 + $0E8..$0EB/$0F8..$0FB) and hud_side_red."""
    # Note: hud_side_blue uses 8x2 = $0E0..$0E3,$0E8..$0EB (row 0) and $0F0..$0F3,$0F8..$0FB (row 1).
    # hud_side_red shares $0E8..$0EB/$0F8..$0FB (the word "ネコ") and uses $0E4..$0E7/$0F4..$0F7 for "あか"!
    # So we render "BLUE" in 32x16 ($0E0..$0E3/$0F0..$0F3), "RED" in 32x16 ($0E4..$0E7/$0F4..$0F7),
    # and "CAT" in 32x16 ($0E8..$0EB/$0F8..$0FB) -> works for BOTH roulette AND HUD left/right!
    blue_txt = texts.get("hud_side_blue", "BLUE CAT").split()
    red_txt = texts.get("hud_side_red", "RED CAT").split()
    w_blue = blue_txt[0] if blue_txt else "BLUE"
    w_red = red_txt[0] if red_txt else "RED"
    w_cat = blue_txt[1] if len(blue_txt) > 1 else "CAT"
    for word, r0_base, r1_base in [(w_blue, 0xE0, 0xF0), (w_red, 0xE4, 0xF4), (w_cat, 0xE8, 0xF8)]:
        c = fonts.render_prop_canvas([word], 32, 16, font="8x16", ink=3, bg=2, outline=1, align="center", valign="center")
        ts = fonts.canvas_to_tiles(c, bpp=2)  # 4 cols x 2 rows
        for col in range(4):
            fc000[(r0_base + col) * 16 : (r0_base + col + 1) * 16] = ts[col]
            fc000[(r1_base + col) * 16 : (r1_base + col + 1) * 16] = ts[4 + col]


HUD_MODE_CAPS = (0x1BC, 0x1BD, 0x1BE, 0x1BF)  # small-plate ends: SET left/right, BTL left/right (D4: full words)
HUD_SCREEN_MAP = 0x0FE000  # the match's BG3 screen map as first loaded


def _tall_tiny(word: str, w: int, ink: int, bg: int) -> list[list[int]]:
    """FONT_TINY at double height (w x 16): a condensed tall face for words in 30 px HUD plates."""
    c = fonts.render_prop_canvas([word], w, 8, font="tiny", ink=ink, bg=bg, align="center", valign="top")
    return [row[:] for row in c for _ in range(2)]


def _install_hud_mode(fc000: bytearray, texts: dict[str, str], entries: list[dict]) -> dict[str, bytes]:
    """Render the Set / Battle mode plates into 0FC000 and return the hud_mode tilemaps by entry id.
    Big plates (32x24, gold border): SET $BC..$BF/$CC..$CF/$DC..$DF (pal 6), BTL $D0..$DB (pal 7), tall tiny font.
    Small dim plates widened from 16 px ($BA,$BB / $C1,$C2) to 32 px: their cloud-background end tiles
    ($B8,$B9 / $C0,$C3, pal 0) are swapped in the tilemap for HUD_MODE_CAPS in the plate's palette."""
    lines = texts.get("hud_mode_set", "SET\nBTL").replace("\\n", "\n").split("\n")
    w_set = lines[0].strip() if lines else "SET"
    w_btl = lines[1].strip() if len(lines) > 1 else "BTL"

    def border(c: list[list[int]], top_bottom_only: bool = False) -> list[list[int]]:
        h, w = len(c), len(c[0])
        for x in range(w):
            c[0][x] = c[h - 1][x] = 1
        if not top_bottom_only:
            for y in range(h):
                c[y][0] = c[y][w - 1] = 1
        return c

    def put_tiles(ts: list[bytes], ids: list[int]) -> None:
        for t, i in zip(ts, ids):
            fc000[i * 16 : (i + 1) * 16] = t

    for word, ids in ((w_set, [0xBC, 0xBD, 0xBE, 0xBF, 0xCC, 0xCD, 0xCE, 0xCF, 0xDC, 0xDD, 0xDE, 0xDF]),
                      (w_btl, list(range(0xD0, 0xDC)))):
        c = [[2] * 32 for _ in range(4)] + _tall_tiny(word, 32, ink=3, bg=2) + [[2] * 32 for _ in range(4)]
        put_tiles(fonts.canvas_to_tiles(border(c), bpp=2), ids)
    # small plates 32x8: tiny glyph rows 0-6 sit on rows 1-7 under a 1px top border; the plate's left/right
    # edges come from the border columns. SET dim: yellow on green (ink 3, bg 2); BTL dim: blue on pink (2 on 3).
    for word, ink, bg, ids in ((w_set, 3, 2, [HUD_MODE_CAPS[0], 0xBA, 0xBB, HUD_MODE_CAPS[1]]),
                               (w_btl, 2, 3, [HUD_MODE_CAPS[2], 0xC1, 0xC2, HUD_MODE_CAPS[3]])):
        g = fonts.render_prop_canvas([word], 32, 8, font="tiny", ink=ink, bg=bg, align="center", valign="top")
        c = [[1] * 32] + g[:7]
        for y in range(8):
            c[y][0] = c[y][31] = 1
        put_tiles(fonts.canvas_to_tiles(c, bpp=2), ids)

    # tilemaps (4x4 words): swap the small plate's end tiles for the caps, in the middle tiles' palette
    out = {}
    for e in entries:
        rows = [[int(w, 16) for w in row.split()] for row in e["words"]]
        for row in rows:
            if (row[1] & 0x3FF) in (0xBA, 0xC1):
                a, b = (HUD_MODE_CAPS[0], HUD_MODE_CAPS[1]) if (row[1] & 0x3FF) == 0xBA else (HUD_MODE_CAPS[2], HUD_MODE_CAPS[3])
                pal = row[1] & 0xFC00
                row[0], row[3] = pal | a, pal | b
        out[e["id"]] = b"".join(_u16_le(w) for row in rows for w in row)
    return out


def _install_quit_and_banners(fe800: bytearray, ff000: bytearray, texts: dict[str, str]) -> None:
    """Render quit_box (0FF000) and banner_win / banner_draw (0FE800) in-place in their overlay tiles."""
    # quit_box: 0FF000 -> tiles $00..$0B/$10..$1B (96x16 question), $0C..$0F/$1C..$1F (32x16 Yes), $2A..$2D/$3A..$3D (32x16 No)
    q_lines = texts["quit_box"].replace("\\n", "\n").split("\n")
    q_head = q_lines[0] if q_lines else "Quit?"
    q_yes = q_lines[1] if len(q_lines) > 1 else "Yes"
    q_no = q_lines[2] if len(q_lines) > 2 else "No"
    if len(q_lines) == 2 and " " in q_lines[1]:
        parts = q_lines[1].split()
        q_yes, q_no = parts[0], parts[-1]

    c_q = fonts.render_prop_canvas([q_head], 96, 16, font="8x16", ink=2, bg=3, align="center", valign="center")
    ts_q = fonts.canvas_to_tiles(c_q, bpp=2)
    for col in range(12):
        ff000[(0x00 + col) * 16 : (0x01 + col) * 16] = ts_q[col]
        ff000[(0x10 + col) * 16 : (0x11 + col) * 16] = ts_q[12 + col]

    for word, r0, r1 in [(q_yes, 0x0C, 0x1C), (q_no, 0x2A, 0x3A)]:
        c_b = fonts.render_prop_canvas([word], 32, 16, font="8x16", ink=2, bg=3, align="center", valign="center")
        ts_b = fonts.canvas_to_tiles(c_b, bpp=2)
        for col in range(4):
            ff000[(r0 + col) * 16 : (r0 + col + 1) * 16] = ts_b[col]
            ff000[(r1 + col) * 16 : (r1 + col + 1) * 16] = ts_b[4 + col]

    # banner_win: 0FE800 tiles $04..$0F across 4 rows (96x32 px, keeping cat face $00..$03/$10..$13/$20..$23/$30..$33)
    w_txt = texts["banner_win"].replace("{cat}", "").strip() or "WINS!"
    c_w = fonts.render_prop_canvas([w_txt], 96, 32, font="8x16", ink=1, bg=3, outline=2, align="center", valign="center")
    ts_w = fonts.canvas_to_tiles(c_w, bpp=2)
    for row in range(4):
        for col in range(12):
            idx = row * 16 + 4 + col
            fe800[idx * 16 : (idx + 1) * 16] = ts_w[row * 12 + col]

    # banner_draw: 0FE800 tiles $40..$4D across 4 rows ($40..$7D, 112x32 px)
    d_txt = texts["banner_draw"].strip() or "DRAW!"
    c_d = fonts.render_prop_canvas([d_txt], 112, 32, font="8x16", ink=1, bg=3, outline=2, align="center", valign="center")
    ts_d = fonts.canvas_to_tiles(c_d, bpp=2)
    for row in range(4):
        for col in range(14):
            idx = 0x40 + row * 16 + col
            fe800[idx * 16 : (idx + 1) * 16] = ts_d[row * 14 + col]


# ---- 2. Battle BG3 2bpp (0F0000-0F0FFF) ----

def _install_battle_font_and_menu(f0000: bytearray, menu_text: str) -> None:
    """Install 95-glyph 8x8 ASCII font at $0A0..$0FE of 0F0000 and render 3 battle_menu moves."""
    for i, ch in enumerate(fonts.ASCII_CHARS):
        t_idx = 0xA0 + i  # $A0..$FE (95 tiles)
        tile_bytes = fonts.encode_2bpp_tile(
            fonts.glyph_to_pixels(fonts.FONT_8X8_CENTERED[ch], ink=3, bg=1, shadow=2)
        )
        f0000[t_idx * 16 : (t_idx + 1) * 16] = tile_bytes

    # Render all 3 move labels into one 64x40 canvas: 8 cols x 5 tile rows. Cols 0-6 are the original tiles
    # $22..$28 .. $62..$68; col 7 uses the blank tiles in BATTLE_MENU_COL8 (the box is widened one column left
    # by _widen_battle_menu_tilemap so "Cat Punch" fits without abbreviating, D4).
    moves = [
        ln.replace("Ⓧ", "").replace("Ⓨ", "").replace("Ⓑ", "").strip()
        for ln in menu_text.replace("\\n", "\n").split("\n")
    ]
    canvas = [[1] * 64 for _ in range(40)]  # index 1 = cream menu paper
    for y_off, move in zip((3, 16, 29), moves[:3]):
        pw = fonts.measure_px(move, "8x8")
        if pw > 62:
            raise ValueError(f"battle_menu move too wide ({pw} > 62 px): {move!r}")
        sub = fonts.render_prop_canvas([move], 64, 10, font="8x8", ink=3, bg=1, shadow=2, align="left", valign="center")
        for y in range(10):
            if 0 <= y_off + y < 40:
                canvas[y_off + y] = sub[y]
    ts = fonts.canvas_to_tiles(canvas, bpp=2)  # 8 cols x 5 rows = 40 tiles
    for r, base in enumerate((0x22, 0x32, 0x42, 0x52, 0x62)):
        for col in range(8):
            t = base + col if col < 7 else BATTLE_MENU_COL8[r]
            f0000[t * 16 : (t + 1) * 16] = ts[r * 8 + col]


def _install_battle_cat_strips(f0000: bytearray, texts: dict[str, str]) -> dict[str, list[list[int]]]:
    """Pre-render vertically-centred 2-row strips into freed 0F0000 slots ($072..$07D, $082..$08D)
    for single-line '{cat} ...' battle bubbles so text aligns vertically beside the 16x16 cat icon."""
    strips: dict[str, list[list[int]]] = {}
    cursor = 0
    for eid in ("battle_bubble_04_win_p1", "battle_bubble_06_victory_p1"):
        word = texts[eid].replace("{cat1}", "").replace("{cat2}", "").strip()
        if "\n" in word.replace("\\n", "\n") or word in strips:
            continue
        pad_l = 3
        pw = pad_l + fonts.measure_px(word, "8x8")
        n_cols = min(6, max(1, (pw + 7) // 8))
        if cursor + n_cols > 12:
            raise ValueError(f"0F0000 battle strip overflow for {word!r}")
        sub = fonts.render_prop_canvas([word], n_cols * 8 - pad_l, 16, font="8x8", ink=3, bg=1, shadow=2, align="left", valign="center")
        canvas = [[1] * (n_cols * 8) for _ in range(16)]
        for y in range(16):
            canvas[y][pad_l:] = sub[y]
        ts = fonts.canvas_to_tiles(canvas, bpp=2)
        row0, row1 = [], []
        for col in range(n_cols):
            t0, t1 = 0x72 + cursor + col, 0x82 + cursor + col
            f0000[t0 * 16 : (t0 + 1) * 16] = ts[col]
            f0000[t1 * 16 : (t1 + 1) * 16] = ts[n_cols + col]
            row0.append(0x2000 | t0)
            row1.append(0x2000 | t1)
        strips[word] = [row0, row1]
        cursor += n_cols
    return strips


BATTLE_MENU_COL8 = (0x6B, 0x6C, 0x6D, 0x6E, 0x6F)  # all-zero, unreferenced tiles in the original 0F0000 set
BATTLE_MENU_MAP = 0x0227B0  # file offset of 04:A7B0, 32x7 BG3 tilemap: speech bubble cols 2-12, menu cols 20-30


def _widen_battle_menu_tilemap(tm: bytes) -> bytes:
    """Move the menu's left frame and button icons one column left (cols 20-29 -> 19-28) and give each text row
    an 8th tile at col 29; col 19 is empty in every row of the original."""
    words = [tm[i] | tm[i + 1] << 8 for i in range(0, len(tm), 2)]
    for r in range(7):
        row = words[r * 32 : (r + 1) * 32]
        assert row[19] == 0, f"battle menu row {r} col 19 not empty"
        row[19:29] = row[20:30]
        if 1 <= r <= 5:
            row[29] = (row[29] & 0xFC00) | BATTLE_MENU_COL8[r - 1]  # same palette/priority as the text row
        words[r * 32 : (r + 1) * 32] = row
    return b"".join(_u16_le(w) for w in words)


def _install_battle_go_block(f0000: bytearray, text: str) -> list[list[int]]:
    """Pre-render 2-line battle_bubble_03_go ('Ready!!\\nBattle!!') into 6x3 freed 0F0000 tiles
    ($090..$09F, $07E..$07F) with a clean 4 px gap between lines so descenders never collide."""
    raw_lines = text.replace("\\n", "\n").split("\n")[:2]
    slots = list(range(0x90, 0xA0)) + [0x7E, 0x7F]
    canvas = fonts.render_prop_canvas(
        raw_lines, 48, 24, font="8x8", ink=3, bg=1, shadow=2, align="center", valign="center", line_step=12
    )
    ts = fonts.canvas_to_tiles(canvas, bpp=2)  # 6 cols x 3 rows = 18 tiles
    rows_out: list[list[int]] = []
    for r in range(3):
        row_w = []
        for c in range(6):
            tid = slots[r * 6 + c]
            f0000[tid * 16 : (tid + 1) * 16] = ts[r * 6 + c]
            row_w.append(0x2000 | tid)
        rows_out.append(row_w)
    return rows_out


def _write_battle_bubble_tilemap(
    entry: dict,
    text: str,
    cat_strips: dict[str, list[list[int]]] | None = None,
    go_block: list[list[int]] | None = None,
) -> bytes:
    """Render an 8x4 battle_bubble tilemap using 0F0000 8x8 ASCII ($0A0..$0FE)."""
    orig_rows = [[int(w, 16) for w in row.split()] for row in entry["words"]]
    grid = [[0x2010 for _ in range(8)] for _ in range(4)]  # $010 = white bubble paper
    eid = entry["id"]

    if "Ⓧ" in text:
        # Centre 16x16 X/Y/B icons across cols 1..6 on rows 0..1 (1 blank col each side)
        for r in range(2):
            for c in range(6):
                grid[r][1 + c] = orig_rows[r][c]
        raw_lines = [ln for ln in text.replace("\\n", "\n").split("\n") if not any(b in ln for b in "ⓍⓎⒷ")]
        for li, line in enumerate(raw_lines[:2]):
            if len(line) > 8:
                raise ValueError(f"{eid} line {li} > 8 cols: {line!r}")
            x = (8 - len(line) + 1) // 2
            for ch in line:
                code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                grid[2 + li][x] = 0x2000 | (0xA0 + (code - 0x20))
                x += 1
    elif "{cat1}" in text or "{cat2}" in text:
        cat_pal = 4 if "{cat1}" in text else 5
        pbits = 0x2000 | (cat_pal << 10)
        clean = text.replace("{cat1}", "").replace("{cat2}", "").strip()
        raw_lines = clean.replace("\\n", "\n").split("\n")
        if len(raw_lines) == 1 and cat_strips is not None and clean in cat_strips:
            strip = cat_strips[clean]
            icon_col = (8 - (2 + len(strip[0]))) // 2
            grid[1][icon_col] = pbits | 0x070
            grid[1][icon_col + 1] = pbits | 0x071
            grid[2][icon_col] = pbits | 0x080
            grid[2][icon_col + 1] = pbits | 0x081
            for c, (w0, w1) in enumerate(zip(strip[0], strip[1])):
                grid[1][icon_col + 2 + c] = w0
                grid[2][icon_col + 2 + c] = w1
        else:
            grid[1][0] = pbits | 0x070
            grid[1][1] = pbits | 0x071
            grid[2][0] = pbits | 0x080
            grid[2][1] = pbits | 0x081
            for li, line in enumerate(raw_lines[:2]):
                if len(line) > 6:
                    raise ValueError(f"{eid} line {li} > 6 cols beside cat: {line!r}")
                x = 3 if len(line) <= 5 else 2
                for ch in line:
                    code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                    grid[1 + li][x] = 0x2000 | (0xA0 + (code - 0x20))
                    x += 1
    elif go_block is not None and eid == "battle_bubble_03_go":
        for r in range(3):
            for c in range(6):
                grid[r][1 + c] = go_block[r][c]
    else:
        raw_lines = text.replace("\\n", "\n").split("\n")
        y0 = 1 if len(raw_lines) <= 2 else 0
        for li, line in enumerate(raw_lines[:4]):
            if len(line) > 8:
                raise ValueError(f"{eid} line {li} > 8 cols: {line!r}")
            x = (8 - len(line) + 1) // 2
            for ch in line:
                code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                grid[y0 + li][x] = 0x2000 | (0xA0 + (code - 0x20))
                x += 1

    buf = bytearray()
    for r in range(4):
        for c in range(8):
            buf.extend(_u16_le(grid[r][c]))
    return bytes(buf)


# ---- 3. Island Map Stage Plates (block 06BA4E) ----

def _patch_stage_plates(blk_map: bytearray, entries: list[dict], texts: dict[str, str]) -> None:
    """Draw all 9 stage plates into one deduplicated tile pool in 06BA4E+$5400 (BG3 chr; only $00..$BF reach VRAM,
    and the map's BG3 uses no tile above the plates'): header glyphs in the 8x8 font, a header over 10 chars in
    the proportional tiny font, stage names proportional 8x16. Pool: $03..$0F + $13..$BF = 186 tiles."""
    chr_base = 0x5400
    free_slots = list(range(0x03, 0x10)) + list(range(0x13, 0xC0))
    tile_pool: dict[bytes, int] = {}
    blank_tile = bytes(16)

    def pooled(t: bytes) -> int:
        if t not in tile_pool:
            if len(tile_pool) >= len(free_slots):
                raise ValueError(f"stage plate tile pool overflow (> {len(free_slots)} unique tiles)")
            tile_pool[t] = free_slots[len(tile_pool)]
            blk_map[chr_base + tile_pool[t] * 16 : chr_base + (tile_pool[t] + 1) * 16] = t
        return tile_pool[t]

    for e in entries:
        blk_off = int(e["file_off"].split("+")[1], 16)
        orig_rows = [[int(w, 16) for w in row.split()] for row in e["words"]]
        grid = [row[:] for row in orig_rows]
        lines = texts[e["id"]].replace("\\n", "\n").split("\n")
        hdr = lines[0] if lines else ""
        name = lines[1] if len(lines) > 1 else ""

        # Find original right border column (6001 on row 0) and widen box cleanly up to col 11 if needed
        orig_rb = next(c for c in range(1, 12) if grid[0][c] == 0x6001)
        orig_inner = orig_rb - 1
        need_hdr = 10 if len(hdr) > 10 else len(hdr)
        need_name = (fonts.measure_px(name, "8x16") + 4 + 7) // 8 if name else 0
        inner_cols = min(10, max(orig_inner, need_hdr, need_name))
        rb = inner_cols + 1
        if rb > orig_rb:
            for c in range(orig_rb, rb):
                grid[0][c] = 0x2002  # top border
                grid[4][c] = 0xA002  # bottom border
            grid[0][rb] = 0x6001
            grid[1][rb] = 0x6011
            grid[2][rb] = 0x6011
            grid[3][rb] = 0x6011
            grid[4][rb] = 0xE001

        # Row 1: header (inner_cols cols, pal 2 = 0x2800); over 10 chars ("Special Stage") in FONT_TINY
        for c in range(1, rb):
            grid[1][c] = 0x2000
        if len(hdr) > 10:
            if fonts.measure_px(hdr, "tiny") > inner_cols * 8:
                raise ValueError(f"{e['id']} header over {inner_cols * 8} px in the tiny font: {hdr!r}")
            c8 = fonts.render_prop_canvas([hdr], inner_cols * 8, 8, font="tiny", ink=1, bg=0, shadow=2, align="left", valign="top")
            for col, t in enumerate(fonts.canvas_to_tiles(c8, bpp=2)):
                if t != blank_tile:
                    grid[1][1 + col] = 0x2800 | pooled(t)
        for i, ch in enumerate(hdr if len(hdr) <= 10 else ""):
            if ch != " ":
                g = fonts.FONT_8X8_CENTERED[ch if 0x20 <= ord(ch) <= 0x7E else "?"]
                grid[1][1 + i] = 0x2800 | pooled(fonts.encode_2bpp_tile(fonts.glyph_to_pixels(g, ink=1, bg=0, shadow=2)))

        # Rows 2..3: stage name (inner_cols x 2 tiles, pal 1 = 0x2400, centred inside the plate's real interior)
        for r in (2, 3):
            for c in range(1, rb):
                grid[r][c] = 0x2000
        c16 = fonts.render_prop_canvas([name], inner_cols * 8, 16, font="8x16", ink=1, bg=0, shadow=2, align="center", valign="center")
        for i, t in enumerate(fonts.canvas_to_tiles(c16, bpp=2)):
            if t != blank_tile:
                grid[2 + i // inner_cols][1 + i % inner_cols] = 0x2400 | pooled(t)

        buf = bytearray()
        for r in range(6):
            for c in range(12):
                buf.extend(_u16_le(grid[r][c]))
        blk_map[blk_off : blk_off + len(buf)] = buf


# ---- 4. Plaza / Cats / Options OBJ + Bank $20 OAM lists & tile_str_opt ----

def _patch_plaza_options_block_and_bank20(
    rom: bytearray,
    orig: bytes,
    log: list[str],
    blk_plaza: bytearray,
    oam_entries: list[dict],
    texts: dict[str, str],
) -> dict[str, int]:
    """Install Options 8x16 (nb=0) & 8x8 (nb=1) ASCII fonts, pack Plaza/Cats 16x16 OAM strips,
    and write all relocated OAM lists, tile_str_opt, pointer tables, and opt8_widths into bank $20."""
    # A. Options nb=0 (053583+$7000..+$8FFF, 256 4bpp tiles): 95-glyph 8x16 ASCII font
    #    Top 8x8 tile at $00..$5E, bottom 8x8 tile at $80..$DE (ink=1, bg=0)
    nb0_base = 0x7000
    for i, ch in enumerate(fonts.ASCII_CHARS):
        r16 = fonts.FONT_8X16[ch]
        top_t = fonts.encode_4bpp_tile(fonts.glyph_to_pixels(r16[:8], ink=1, bg=0))
        bot_t = fonts.encode_4bpp_tile(fonts.glyph_to_pixels(r16[8:], ink=1, bg=0))
        blk_plaza[nb0_base + i * 32 : nb0_base + (i + 1) * 32] = top_t
        blk_plaza[nb0_base + (0x80 + i) * 32 : nb0_base + (0x80 + i + 1) * 32] = bot_t

    # B. Options nb=1 (053583+$9000..+$A7FF, 192 4bpp tiles): 95-glyph 8x8 ASCII font
    #    Skips $59 (solid colour square used by Formation preview!).
    #    Cols 0..adv-1 use bg=3 (seamless yellow highlight bar in pal 3, dark blue in pal 0);
    #    cols adv..7 use bg=0 (TRUE SNES sprite transparent so adjacent proportional sprites NEVER clip!).
    nb1_base = 0x9000
    opt8_widths = bytearray([6] * 128)
    for ch in fonts.ASCII_CHARS:
        slot = OPT8_CHAR_TO_TILE[ch]
        adv = fonts.WIDTH_8X8[ch]
        px = fonts.glyph_to_pixels(fonts.FONT_8X8[ch], ink=1, bg=3)
        for y in range(8):
            for x in range(adv, 8):
                px[y][x] = 0
        blk_plaza[nb1_base + slot * 32 : nb1_base + (slot + 1) * 32] = fonts.encode_4bpp_tile(px)
        opt8_widths[slot] = adv
    put(rom, OPT8_WIDTHS_OFF, bytes(opt8_widths), "opt8_widths", orig, log)

    # C. Plaza & Cats 16x16 4bpp sprite strip packer into 053583+$3000..+$4FFF (64 16x16 slots)
    #    Slot index s (0..63) -> OAM tile = ((s // 8) * 32) + ((s % 8) * 2)
    #    Must preserve tile $20 (paw cursor, slot 8) and tile $66 (up/down arrow, slot 27)!
    def slot_to_oam_tile(s: int) -> int:
        return (s // 8) * 0x20 + (s % 8) * 2

    plaza_base = 0x3000
    reserved_tiles = {0x20, 0x66}
    plaza_slots = [s for s in range(64) if slot_to_oam_tile(s) not in reserved_tiles]
    plaza_pool: dict[bytes, int] = {}
    plaza_pos = 0
    blank_16x16 = bytes(128)

    def alloc_16x16(t4_quad: bytes) -> int:
        nonlocal plaza_pos
        if t4_quad in plaza_pool:
            return plaza_pool[t4_quad]
        if plaza_pos >= len(plaza_slots):
            raise ValueError("Plaza/Cats 16x16 OBJ slot pool overflow (>62 unique 16x16 sprites)")
        oam_t = slot_to_oam_tile(plaza_slots[plaza_pos])
        plaza_pos += 1
        plaza_pool[t4_quad] = oam_t
        # Write 4 8x8 tiles: t, t+1, t+16, t+17
        for idx, sub_off in [(oam_t, 0), (oam_t + 1, 32), (oam_t + 16, 64), (oam_t + 17, 96)]:
            blk_plaza[plaza_base + idx * 32 : plaza_base + (idx + 1) * 32] = t4_quad[sub_off : sub_off + 32]
        return oam_t

    def pack_oam_strip_line(
        line: str,
        x_start: int,
        x_end: int,
        y: int,
        ink: int,
        outline: int,
        highlight: int | None,
        align: str = "left",
        font_name: str = "8x16",
    ) -> list[bytes]:
        sub_lines = line.replace("\\n", "\n").split("\n")
        px_w = max(16, max(fonts.measure_px(sl, font_name) for sl in sub_lines) + 2)
        max_w = x_end - x_start
        if px_w > max_w:
            raise ValueError(f"Plaza/Cats strip too wide ({px_w} > {max_w} px): {line!r}")
        w16 = min(max_w if max_w % 16 == 0 else ((max_w + 15) // 16) * 16, ((px_w + 15) // 16) * 16)
        c = fonts.render_prop_canvas(
            sub_lines, w16, 16, font=font_name, ink=ink, bg=0, outline=outline, highlight=highlight,
            align="center" if align == "center" else "left", valign="center", line_step=8,
        )
        n_spr = w16 // 16
        if align == "center":
            x0 = x_start + (max_w - w16) // 2
        else:
            x0 = x_start
        recs = []
        for s in range(n_spr):
            # Extract 16x16 block as 4 8x8 tiles: TL, TR, BL, BR
            quad = bytearray()
            for ty in (0, 8):
                for tx in (s * 16, s * 16 + 8):
                    sub = [c[ty + r][tx : tx + 8] for r in range(8)]
                    quad.extend(fonts.encode_4bpp_tile(sub))
            qb = bytes(quad)
            if qb == blank_16x16:
                continue
            oam_t = alloc_16x16(qb)
            recs.append(bytes((x0 + s * 16, y, oam_t, 0x30)))
        return recs

    def build_opt_8x16_or_8x8_oam(
        lines: list[str],
        x_left: int,
        x_right: int,
        ys: list[int],
        align: str = "center",
        force_8x8: bool = False,
    ) -> list[bytes]:
        """Build proportional OAM records for Options (nb=0 8x16 stacked pairs, or nb=1 8x8 if >31 chars)."""
        non_space = sum(1 for ln in lines for ch in ln if ch != " ")
        use_8x8 = force_8x8 or (non_space > 31)
        recs = []
        max_w = x_right - x_left
        for li, line in enumerate(lines):
            y = ys[li] if li < len(ys) else (ys[-1] + (li - len(ys) + 1) * (10 if use_8x8 else 16))
            wt = fonts.WIDTH_8X8 if use_8x8 else fonts.WIDTH_8X16
            lw = max(0, sum(wt.get(c, 6) for c in line) - (1 if line else 0))
            if lw > max_w:
                raise ValueError(f"Options OAM line too wide ({lw} > {max_w} px): {line!r}")
            if align == "center":
                x = x_left + (max_w - lw) // 2
            elif align == "right":
                x = x_right - lw
            else:
                x = x_left
            for ch in line:
                adv = wt.get(ch, 6)
                if ch != " ":
                    code = ord(ch) if 0x20 <= ord(ch) <= 0x7E else ord("?")
                    if use_8x8:
                        slot = OPT8_CHAR_TO_TILE[chr(code)]
                        recs.append(bytes((x & 0xFF, y & 0xFF, slot, 0x31)))  # nb=1, pal 0
                    else:
                        idx = code - 0x20
                        recs.append(bytes((x & 0xFF, y & 0xFF, idx, 0x30)))          # top 8x8
                        recs.append(bytes((x & 0xFF, (y + 8) & 0xFF, 0x80 + idx, 0x30)))  # bot 8x8
                x += adv
        if len(recs) > 63:
            raise ValueError(f"Options OAM list overflow ({len(recs)} > 63 sprites): {lines!r}")
        return recs

    by_id = {e["id"]: e for e in oam_entries}
    by_cpu_orig = {int(e["addr"].split(":")[1], 16): e for e in oam_entries}

    # Build every OAM list payload
    oam_bytes: dict[str, bytes] = {}
    # 1. Plaza title (purple: ink=8, outline=9, highlight=7; plank x=52..204, y=42)
    recs = pack_oam_strip_line(texts["oam_plaza_title"], 52, 204, 42, ink=8, outline=9, highlight=7, align="center")
    oam_bytes["oam_plaza_title"] = b"".join(recs) + b"\xff"

    # 2. Plaza main menu (green: ink=4, outline=6, highlight=5; x=72..200, y=70, 102, 134)
    recs = []
    for ln, y in zip(texts["oam_plaza_main"].replace("\\n", "\n").split("\n"), (70, 102, 134)):
        recs.extend(pack_oam_strip_line(ln, 72, 200, y, ink=4, outline=6, highlight=5, align="left"))
    oam_bytes["oam_plaza_main"] = b"".join(recs) + b"\xff"

    # 3. Plaza start submenu (green: x=72..200, y=70, 102)
    recs = []
    for ln, y in zip(texts["oam_plaza_start"].replace("\\n", "\n").split("\n"), (70, 102)):
        recs.extend(pack_oam_strip_line(ln, 72, 200, y, ink=4, outline=6, highlight=5, align="left"))
    oam_bytes["oam_plaza_start"] = b"".join(recs) + b"\xff"

    # 4. Cats heading (pink/purple: ink=8, outline=9, highlight=7; x=52..204, y=38; PRESERVE paw/arrow tail records!)
    orig_cats_recs = [bytes.fromhex(r) for r in by_id["oam_cats_heading"]["records"]]
    tail_cats = [r for r in orig_cats_recs if r[2] in (0x20, 0x66)]
    recs = pack_oam_strip_line(texts["oam_cats_heading"], 52, 204, 38, ink=8, outline=9, highlight=7, align="center")
    oam_bytes["oam_cats_heading"] = b"".join(recs + tail_cats) + b"\xff"

    # 5. Cat breeds (white/black: ink=10, outline=11; x=104..152, y=106; PRESERVE pattern grid nb=1 records!)
    for bid in ("oam_breed_amesho", "oam_breed_abi", "oam_breed_mike", "oam_breed_persha"):
        orig_b = [bytes.fromhex(r) for r in by_id[bid]["records"]]
        grid_recs = [r for r in orig_b if (r[3] & 1) == 1]
        recs = pack_oam_strip_line(texts[bid], 104, 152, 106, ink=10, outline=11, highlight=None, align="left", font_name="tiny")
        oam_bytes[bid] = b"".join(recs + grid_recs) + b"\xff"

    # 6. Options non-text checkboxes (verbatim)
    oam_bytes["data_0F_C0D1_opt_boxes"] = extract.encode_oam_list(by_id["data_0F_C0D1_opt_boxes"])

    # 7. Options descriptions (box interior x=20..236 = 216 px; 2 lines at y=136,152 or 144,160; 3 lines at y=134,144,154)
    oam_bytes["oam_opt_empty"] = b"\xff"
    for did, ys in [
        ("oam_opt_desc_order", [144, 160]),
        ("oam_opt_desc_com", [136, 152]),
        ("oam_opt_desc_rules", [136, 152]),
        ("oam_opt_desc_breed_unused", [144, 160]),
        ("oam_opt_desc_solo", [144, 160]),
        ("oam_opt_desc_return", [160]),
    ]:
        lines = texts[did].replace("\\n", "\n").split("\n")
        if len(lines) >= 3:
            ys = [136, 146, 156]
        recs = build_opt_8x16_or_8x8_oam(lines, 20, 236, ys, align="center")
        oam_bytes[did] = b"".join(recs) + b"\xff"

    # 8. Options 8x8 preview subheaders (right-aligned to x=128, y=176,184,192, nb=1)
    for sid in ("oam_opt_sub_com", "oam_opt_sub_rules"):
        lines = texts[sid].replace("\\n", "\n").split("\n")
        recs = build_opt_8x16_or_8x8_oam(lines, 32, 128, [176, 184, 192], align="right", force_8x8=True)
        oam_bytes[sid] = b"".join(recs) + b"\xff"

    # 9. Options edit headings (COM x=24..100, Rules x=18..118, Solo x=24..232)
    oam_bytes["oam_opt_edit_com"] = (
        b"".join(build_opt_8x16_or_8x8_oam(texts["oam_opt_edit_com"].replace("\\n", "\n").split("\n"), 24, 100, [144, 160, 176], align="left"))
        + b"\xff"
    )
    oam_bytes["oam_opt_edit_rules"] = (
        b"".join(build_opt_8x16_or_8x8_oam(texts["oam_opt_edit_rules"].replace("\\n", "\n").split("\n"), 18, 118, [144, 160, 176], align="left"))
        + b"\xff"
    )
    oam_bytes["oam_opt_edit_solo"] = (
        b"".join(build_opt_8x16_or_8x8_oam(texts["oam_opt_edit_solo"].replace("\\n", "\n").split("\n"), 24, 232, [152], align="center"))
        + b"\xff"
    )

    # Write the 8 fixed-slot OAM lists
    for eid, (file_off, _cpu_lo) in DIRECT_OAM_SLOTS.items():
        blob = oam_bytes[eid]
        if len(blob) > 256:
            raise ValueError(f"{eid}: OAM list {len(blob)} bytes > 256-byte slot")
        put(rom, file_off, blob, f"oam:{eid}", orig, log)

    # Dynamically pack pointer-table OAM lists & tile_str_opt into $20:9000..
    cur_cpu = DYN_BANK20_START
    dyn_addr: dict[str, int] = {}

    def alloc_dyn(name: str, blob: bytes) -> int:
        nonlocal cur_cpu
        addr = cur_cpu
        file_off = BANK20_BASE + (addr - 0x8000)
        if addr + len(blob) > 0x10000:
            raise ValueError(f"Bank $20 overflow writing {name}")
        put(rom, file_off, blob, name, orig, log)
        cur_cpu += len(blob)
        return addr

    for eid in (
        "oam_breed_amesho", "oam_breed_abi", "oam_breed_mike", "oam_breed_persha",
        "oam_opt_desc_order", "oam_opt_desc_com", "oam_opt_desc_rules",
        "oam_opt_desc_solo", "oam_opt_desc_return", "oam_opt_empty",
        "oam_opt_sub_com", "oam_opt_sub_rules",
    ):
        dyn_addr[eid] = alloc_dyn(f"oam:{eid}", oam_bytes[eid])

    # Encode all 13 tile_str_opt entries as 1-byte tile indices (OPT8_CHAR_TO_TILE) + 0xFF
    tstr_addr_by_orig_cpu: dict[int, int] = {}
    for e in oam_entries:
        if e["format"] != "tile_string":
            continue
        s = " " + texts[e["id"]]  # leading space: highlight margin left of the first letter's stroke
        bs = bytes(OPT8_CHAR_TO_TILE[ch if 0x20 <= ord(ch) <= 0x7E else "?"] for ch in s) + b"\xff"
        orig_cpu = int(e["addr"].split(":")[1], 16)
        tstr_addr_by_orig_cpu[orig_cpu] = alloc_dyn(f"tstr:{e['id']}", bs)

    # Write pointer tables into bank $20
    put(
        rom, TBL_BREED_OFF,
        b"".join(_u16_le(dyn_addr[k]) for k in ("oam_breed_amesho", "oam_breed_abi", "oam_breed_mike", "oam_breed_persha")),
        "tbl_breed", orig, log,
    )
    put(
        rom, TBL_OPT_DESC_OFF,
        b"".join(_u16_le(dyn_addr[k]) for k in (
            "oam_opt_desc_order", "oam_opt_desc_com", "oam_opt_desc_rules", "oam_opt_desc_solo", "oam_opt_desc_return"
        )),
        "tbl_opt_desc", orig, log,
    )
    put(
        rom, TBL_OPT_SUB_OFF,
        b"".join(_u16_le(dyn_addr[k]) for k in (
            "oam_opt_empty", "oam_opt_sub_com", "oam_opt_sub_rules", "oam_opt_empty", "oam_opt_empty"
        )),
        "tbl_opt_sub", orig, log,
    )
    tstr_order_cpu = [int(p, 16) for p in by_id["data_0F_C1D9_ptrs"]["ptrs_raw"]]
    put(
        rom, TBL_TSTR_OFF,
        b"".join(_u16_le(tstr_addr_by_orig_cpu[c]) for c in tstr_order_cpu),
        "tbl_tstr", orig, log,
    )

    addrs: dict[str, int] = {}
    for eid, (_file_off, cpu_lo) in DIRECT_OAM_SLOTS.items():
        if eid != "data_0F_C0D1_opt_boxes":
            addrs[eid] = 0x200000 | cpu_lo
    for eid, cpu_lo in dyn_addr.items():
        if eid != "oam_opt_empty":
            addrs[eid] = 0x200000 | cpu_lo
    for e in oam_entries:
        if e["format"] == "tile_string":
            orig_cpu = int(e["addr"].split(":")[1], 16)
            addrs[e["id"]] = 0x200000 | tstr_addr_by_orig_cpu[orig_cpu]
        elif e["id"] == "oam_opt_desc_breed_unused":
            addrs[e["id"]] = int(e["addr"].replace(":", ""), 16)
    return addrs


def build_patched_rom(
    orig_rom_path: Path,
    script_dir: Path,
    out_path: Path,
    marker: bool = False,
    writes_path: Path | None = None,
    strings_path: Path | None = None,
) -> tuple[bytes, int]:
    """Build the 2 MiB patched ROM (marker or English) and return (rom_bytes, entries_written)."""
    orig = orig_rom_path.read_bytes()
    docs = _load_scripts(script_dir)

    # Collect target text per non-data entry
    texts: dict[str, str] = {}
    for doc in docs.values():
        for e in doc["entries"]:
            if e.get("non_text") or e.get("format") == "graphics":
                continue
            if marker:
                texts[e["id"]] = marker_text_for(e)
            else:
                texts[e["id"]] = e.get("en") or e.get("jp", "")

    # Expand 1 MiB -> 2 MiB (0xFF filled)
    rom = bytearray(orig)
    rom.extend(b"\xff" * (0x200000 - len(rom)))
    log: list[str] = []

    # 1. Assemble static asm/patch.asm via asar into a temp copy and record every diff through put()
    with tempfile.TemporaryDirectory() as td:
        tmp_rom = Path(td) / "tmp.sfc"
        tmp_rom.write_bytes(rom)
        res = subprocess.run(
            [str(ASAR), "--fix-checksum=off", str(PATCH_ASM), str(tmp_rom)],
            capture_output=True, text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"asar failed:\n{res.stdout}\n{res.stderr}")
        patched_asm = tmp_rom.read_bytes()

    # Log contiguous runs changed by asar
    i = 0
    while i < len(patched_asm):
        if patched_asm[i] != rom[i]:
            j = i
            while j < len(patched_asm) and patched_asm[j] != rom[j]:
                j += 1
            put(rom, i, patched_asm[i:j], "asm/patch.asm", orig, log)
            i = j
        else:
            i += 1

    # 2. Match BG3 tilesets (0FC000, 0FF400, 0FE800, 0FF000) & tilemaps
    fc000 = bytearray(orig[0xFC000:0xFE000])
    ff400 = bytearray(orig[0xFF400:0xFFA00])
    fe800 = bytearray(orig[0xFE800:0xFF000])
    ff000 = bytearray(orig[0xFF000:0xFF400])
    _install_bg3_match_fonts(fc000, ff400)

    # top_box (11 entries) + item_name (7 entries)
    top_entries = [e for e in docs["top_box.json"]["entries"] if e["box"] == "top_box"]
    item_entries = [e for e in docs["top_box.json"]["entries"] if e["box"] == "item_name"]
    for e in top_entries:
        off = int(e["file_off"], 16)
        put(rom, off, _write_topbox_tilemap(e, texts[e["id"]]), f"topbox:{e['id']}", orig, log)
    item_leftover: list[int] = []
    item_tms = _install_item_names(fc000, item_entries, texts, leftover_out=item_leftover)
    for e in item_entries:
        off = int(e["file_off"], 16)
        put(rom, off, item_tms[e["id"]], f"item:{e['id']}", orig, log)

    # prompt_box (17 entries)
    icon_strips = None if marker else _alloc_prompt_icon_strips(
        fc000, docs["prompt_box.json"]["entries"], texts, extra_slots=item_leftover
    )
    for e in docs["prompt_box.json"]["entries"]:
        off = int(e["file_off"], 16)
        put(rom, off, _write_prompt_tilemap(e, texts[e["id"]], icon_strips=icon_strips), f"prompt:{e['id']}", orig, log)

    _install_hud_sides(fc000, texts)
    hud_entries = [e for e in docs["match_ui.json"]["entries"] if e["box"] == "hud_mode"]
    for eid, tm in _install_hud_mode(fc000, texts, hud_entries).items():
        e = next(x for x in hud_entries if x["id"] == eid)
        put(rom, int(e["file_off"], 16), tm, f"hud_mode:{eid}", orig, log)
    # the match's first BG3 screen map (0FE000, 32x32) draws the Set-mode plates itself: same cap swap there
    hud_map_row = HUD_SCREEN_MAP + 7 * 64 + 27 * 2  # small Battle plate at screen col 27-30, row 7
    assert orig[hud_map_row : hud_map_row + 8] == bytes.fromhex("C020C13CC23CC320"), "0FE000 HUD map moved"
    put(rom, hud_map_row, _u16_le(0x3C00 | HUD_MODE_CAPS[2]) + orig[hud_map_row + 2 : hud_map_row + 6]
        + _u16_le(0x3C00 | HUD_MODE_CAPS[3]), "hud_mode:0FE000 screen map", orig, log)
    _install_quit_and_banners(fe800, ff000, texts)

    put(rom, 0xFF400, bytes(ff400), "chr:0FF400", orig, log)
    put(rom, 0xFE800, bytes(fe800), "chr:0FE800", orig, log)
    put(rom, 0xFF000, bytes(ff000), "chr:0FF000", orig, log)

    # 3. Battle BG3 tileset (0F0000) & battle_bubble tilemaps
    f0000 = bytearray(orig[0xF0000:0xF1000])
    _install_battle_font_and_menu(f0000, texts["battle_menu"])
    cat_strips = None if marker else _install_battle_cat_strips(f0000, texts)
    go_block = None if marker else _install_battle_go_block(f0000, texts["battle_bubble_03_go"])
    put(rom, 0xF0000, bytes(f0000), "chr:0F0000", orig, log)
    put(rom, BATTLE_MENU_MAP, _widen_battle_menu_tilemap(orig[BATTLE_MENU_MAP:BATTLE_MENU_MAP + 0x1C0]),
        "battle_menu:tilemap", orig, log)
    for e in docs["match_ui.json"]["entries"]:
        if e["box"] == "battle_bubble":
            off = int(e["file_off"], 16)
            put(rom, off, _write_battle_bubble_tilemap(e, texts[e["id"]], cat_strips=cat_strips, go_block=go_block), f"battle:{e['id']}", orig, log)

    # 4. Decompress LZ blocks 053583 (plaza/options), 06BA4E (island map), 063B33 (result screens)
    blk_plaza_raw, _ = lz.decompress(orig, 0x053583)
    blk_plaza = bytearray(blk_plaza_raw)
    oam_addrs = _patch_plaza_options_block_and_bank20(
        rom, orig, log, blk_plaza, docs["oam_lists.json"]["entries"], texts
    )

    blk_map_raw, _ = lz.decompress(orig, 0x06BA4E)
    blk_map = bytearray(blk_map_raw)
    _patch_stage_plates(blk_map, docs["stage_plates.json"]["entries"], texts)

    blk_res_raw, _ = lz.decompress(orig, 0x063B33)
    blk_res = bytearray(blk_res_raw)

    # 5. Re-import all 21 English graphics redraws (Phase 7; skipped in Phase 5 --marker build)
    gfx_count = 0
    if not marker:
        gfx_count = gfx_import.apply_all_graphics(
            rom, orig, log, put, fc000,
            blk_plaza, blk_plaza_raw,
            blk_map, blk_map_raw,
            blk_res, blk_res_raw,
            docs["graphics_text.json"]["entries"],
        )

    put(rom, 0xFC000, bytes(fc000), "chr:0FC000", orig, log)

    # 6. Recompress edited LZ blocks into banks $21, $22, $23
    blk_plaza_lz = lz.compress(bytes(blk_plaza), planar=False)
    if len(blk_plaza_lz) > 0x8000:
        raise ValueError(f"053583 recompressed > 32 KB bank ($21): {len(blk_plaza_lz)}")
    put(rom, 0x108000, blk_plaza_lz, "lz:053583@bank21", orig, log)

    blk_map_lz = lz.compress(bytes(blk_map), planar=False)
    if len(blk_map_lz) > 0x8000:
        raise ValueError(f"06BA4E recompressed > 32 KB bank ($22): {len(blk_map_lz)}")
    put(rom, 0x110000, blk_map_lz, "lz:06BA4E@bank22", orig, log)

    blk_res_lz = lz.compress(bytes(blk_res), planar=False)
    if len(blk_res_lz) > 0x8000:
        raise ValueError(f"063B33 recompressed > 32 KB bank ($23): {len(blk_res_lz)}")
    put(rom, 0x118000, blk_res_lz, "lz:063B33@bank23", orig, log)

    # Delete stale ROM first before writing (platform-snes.md)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.exists():
        out_path.unlink()
    out_path.write_bytes(rom)
    if writes_path is not None:
        writes_path.parent.mkdir(parents=True, exist_ok=True)
        writes_path.write_text("\n".join(log) + "\n", encoding="utf-8", newline="\n")
    if strings_path is not None:
        srows = ["# id\taddr"]
        for fname in ("prompt_box.json", "top_box.json", "match_ui.json"):
            for e in docs[fname]["entries"]:
                if e.get("non_text"):
                    continue
                srows.append(f"{e['id']}\t{int(e['addr'].replace(':', ''), 16):06X}")
        for e in docs["stage_plates.json"]["entries"]:
            blk_off = int(e["file_off"].split("+")[1], 16)
            srows.append(f"{e['id']}\t{0x7F0000 | blk_off:06X}")
        for e in docs["oam_lists.json"]["entries"]:
            if e["id"] in oam_addrs:
                srows.append(f"{e['id']}\t{oam_addrs[e['id']]:06X}")
        strings_path.parent.mkdir(parents=True, exist_ok=True)
        strings_path.write_text("\n".join(srows) + "\n", encoding="utf-8", newline="\n")
    return bytes(rom), len(texts) + gfx_count
