"""Phase 7 graphics re-importer: renders all 21 English graphics-text rows directly from the original ROM
(and its decompressed LZ blocks 053583, 06BA4E, 063B33) and writes the updated tiles and tilemaps through
the build without needing gitignored PPU dumps or PNGs.

Every row in gfx/rows.tsv is covered and asserted; tests/test_gfx.py verifies byte-for-byte pixel equivalence
against gfx.redraw() (the PPU-dump preview renderer).
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import fonts  # noqa: E402
import gfx  # noqa: E402

# Fixed-tile raw ROM grids (row-major tile IDs, verified against PPU dumps via tools/gfxsrc.py)
TITLE_PROMPT_CHR = 0x04CD71
TITLE_PROMPT_TILES = [
    [0x0B3, 0x0B4, 0x0B5, 0x0B6, 0x0B7, 0x0B8, 0x0B9, 0x0BA, 0x0BB, 0x0BC, 0x0BD, 0x0BE, 0x0BF, 0x0C0, 0x0CF, 0x0D0, 0x0D1, 0x0D2],
    [0x0C1, 0x0C2, 0x0C3, 0x0C4, 0x0C5, 0x0C6, 0x0C7, 0x0C8, 0x0C9, 0x0CA, 0x0CB, 0x0CC, 0x0CD, 0x0CE, 0x0D3, 0x0D4, 0x0D5, 0x0D6],
]

HUD_FIRST_MOVE_TILES = [
    [0x0EC, 0x0ED, 0x1EA, 0x1EB, 0x1EC, 0x1ED, 0x1EE, 0x1EF],
    [0x0FC, 0x0FD, 0x1FA, 0x1FB, 0x1FC, 0x1FD, 0x1FE, 0x1FF],
]

HUD_BG2_CHR = 0x0F8000
HUD_BLUE_TILES = [
    [0x1D4, 0x1D5, 0x1D6],  # pal 0
    [0x1CE, 0x1CF, 0x1DC],  # pal 2
    [0x1C7, 0x1C8, 0x1C9],  # pal 2
]
HUD_RED_TILES = [
    [0x1ED, 0x1EE, 0x1EF],  # pal 0
    [0x1FD, 0x1FE, 0x1FF],  # pal 2
    [0x1D8, 0x1D9, 0x1DA],  # pal 2
]
# Exact CGRAM nearest-color matches from pal 2 (base 32) to pal 0 (base 0) on match_s1 BG2:
#   white: pal2[12] (248,248,248) -> pal0[1] (248,248,248)
#   blue:  pal2[8]  (104,168,248) -> pal0[4] (104,168,248)
#   pink:  pal2[11] (208,128,192) -> pal0[8] (208,128,192)
HUD_PAL_MAP = {(0, 12): 1, (0, 8): 4, (0, 11): 8}

# 4 identical copies of the cat OBJ sprite sheets (one per cat breed)
CAT_OBJ_BASES = (0x080000, 0x088000, 0x090000, 0x098000)

# LZ block tilemap/CHR specs: (block_name, chr_base, max_tiles, all_tmaps, [(row_id, [target_tmaps]), ...])
LZ_GROUPS = [
    (
        "plaza_bg1", "053583", 0x0000, 0x100, (0x2000, 0x2800),
        [("gfx_03_plaza_graffiti", (0x2000,))],
    ),
    (
        "options_bg1", "053583", 0x5000, 0x100, (0xA000,),
        [
            ("gfx_04_opt_heading", (0xA000,)),
            ("gfx_05_opt_btn_order", (0xA000,)),
            ("gfx_06_opt_btn_rules", (0xA000,)),
            ("gfx_07_opt_btn_com", (0xA000,)),
            ("gfx_08_opt_btn_solo", (0xA000,)),
            ("gfx_09_opt_btn_return", (0xA000,)),
        ],
    ),
    (
        "map_bg2", "06BA4E", 0x3C00, 0xC0, (0x6800,),
        [("gfx_10_map_banner", (0x6800,))],
    ),
    (
        "result_bg1", "063B33", 0x0000, 0x2C0, (0x7000, 0x7800, 0x8000),
        [
            ("gfx_18_win_next_heading", (0x7800,)),
            ("gfx_18b_win_special_heading", (0x8000,)),
            ("gfx_19_password_heading", (0x7800, 0x8000)),
            ("gfx_20_lose_retry_heading", (0x7000,)),
            ("gfx_21_lose_btn_retry", (0x7000,)),
            ("gfx_22_lose_btn_quit", (0x7000,)),
        ],
    ),
]


def _decode_tile(buf: bytes | bytearray, off: int, bpp: int) -> list[list[int]]:
    """Decode one 8x8 SNES planar 2bpp (16 B) or 4bpp (32 B) tile into an 8x8 index grid."""
    out = [[0] * 8 for _ in range(8)]
    for y in range(8):
        b0 = buf[off + y * 2]
        b1 = buf[off + y * 2 + 1]
        if bpp == 4:
            b2 = buf[off + 16 + y * 2]
            b3 = buf[off + 16 + y * 2 + 1]
            for x in range(8):
                sh = 7 - x
                out[y][x] = ((b0 >> sh) & 1) | (((b1 >> sh) & 1) << 1) | (((b2 >> sh) & 1) << 2) | (((b3 >> sh) & 1) << 3)
        else:
            for x in range(8):
                sh = 7 - x
                out[y][x] = ((b0 >> sh) & 1) | (((b1 >> sh) & 1) << 1)
    return out


def _read_fixed_grid(
    buf: bytes | bytearray, chr_base: int, tile_grid: list[list[int]], bpp: int, row_pals: list[int]
) -> tuple[list[list[int]], list[list[int]]]:
    tb = bpp * 8
    rows_n, cols_n = len(tile_grid), len(tile_grid[0])
    idx = [[0] * (cols_n * 8) for _ in range(rows_n * 8)]
    pal = [[0] * (cols_n * 8) for _ in range(rows_n * 8)]
    for tr in range(rows_n):
        p_base = row_pals[tr] * (1 << bpp)
        for tc in range(cols_n):
            px = _decode_tile(buf, chr_base + tile_grid[tr][tc] * tb, bpp)
            for yy in range(8):
                idx[tr * 8 + yy][tc * 8 : tc * 8 + 8] = px[yy]
                for xx in range(8):
                    pal[tr * 8 + yy][tc * 8 + xx] = p_base
    return idx, pal


def _read_tmap_rect(
    blk: bytes | bytearray, chr_base: int, tmap_off: int, x: int, y: int, w: int, h: int, bpp: int = 4
) -> tuple[list[list[int]], list[list[int]]]:
    assert x % 8 == 0 and y % 8 == 0 and w % 8 == 0 and h % 8 == 0
    tb = bpp * 8
    idx = [[0] * w for _ in range(h)]
    pal = [[0] * w for _ in range(h)]
    for cy in range(h // 8):
        for cx in range(w // 8):
            m_off = tmap_off + (((y // 8 + cy) * 32) + (x // 8 + cx)) * 2
            word = blk[m_off] | (blk[m_off + 1] << 8)
            t = word & 0x3FF
            p_base = ((word >> 10) & 7) * (1 << bpp)
            hf = bool(word & 0x4000)
            vf = bool(word & 0x8000)
            px = _decode_tile(blk, chr_base + t * tb, bpp)
            for yy in range(8):
                for xx in range(8):
                    idx[cy * 8 + yy][cx * 8 + xx] = px[7 - yy if vf else yy][7 - xx if hf else xx]
                    pal[cy * 8 + yy][cx * 8 + xx] = p_base
    return idx, pal


def _read_obj_sheet_rect(orig: bytes, base_off: int, x: int, y: int, w: int, h: int, subpal: int) -> tuple[list[list[int]], list[list[int]]]:
    idx = [[0] * w for _ in range(h)]
    for Y in range(h):
        for X in range(w):
            ty, tx = (y + Y) // 8, (x + X) // 8
            px = _decode_tile(orig, base_off + (ty * 16 + tx) * 32, 4)
            idx[Y][X] = px[(y + Y) % 8][(x + X) % 8]
    return idx, [[subpal * 16] * w for _ in range(h)]


def redraw_from_rom(
    orig: bytes,
    blocks: dict[str, bytes | bytearray],
    rid: str,
    text: str,
    rows_map: dict[str, dict] | None = None,
) -> tuple[list[list[int]], list[list[int]]]:
    """Render one graphics row directly from the original ROM + decompressed LZ blocks, returning (out_idx, out_pal)."""
    r = (rows_map or gfx.rows())[rid]
    if rid == "gfx_02_title_prompt":
        idx, pal = _read_fixed_grid(orig, TITLE_PROMPT_CHR, TITLE_PROMPT_TILES, 4, [0, 0])
        out, opal, *_ = gfx.redraw_grid(r, text, idx, pal)
        return out, opal
    if rid == "gfx_11_hud_first_move":
        idx, pal = _read_fixed_grid(orig, 0x0FC000, HUD_FIRST_MOVE_TILES, 2, [4, 4])
        out, opal, *_ = gfx.redraw_grid(r, text, idx, pal)
        return out, opal
    if rid == "gfx_12_hud_blue":
        idx, pal = _read_fixed_grid(orig, HUD_BG2_CHR, HUD_BLUE_TILES, 4, [0, 2, 2])
        out, opal, *_ = gfx.redraw_grid(r, text, idx, pal, pal_map=HUD_PAL_MAP)
        return out, opal
    if rid == "gfx_13_hud_red":
        idx, pal = _read_fixed_grid(orig, HUD_BG2_CHR, HUD_RED_TILES, 4, [0, 2, 2])
        out, opal, *_ = gfx.redraw_grid(r, text, idx, pal, pal_map=HUD_PAL_MAP)
        return out, opal
    if r["dump"].startswith("rom:"):
        _, off_hex, _, sub = r["dump"].split(":")
        idx, pal = _read_obj_sheet_rect(orig, int(off_hex, 16), r["x"], r["y"], r["w"], r["h"], int(sub))
        out, opal, *_ = gfx.redraw_grid(r, text, idx, pal)
        return out, opal

    for _gname, blk_name, chr_base, _max_t, _all_tms, members in LZ_GROUPS:
        for m_rid, target_tms in members:
            if m_rid == rid:
                idx, pal = _read_tmap_rect(blocks[blk_name], chr_base, target_tms[0], r["x"], r["y"], r["w"], r["h"], 4)
                out, opal, *_ = gfx.redraw_grid(r, text, idx, pal)
                return out, opal
    raise KeyError(f"gfx_import: unhandled graphics row {rid!r}")


def _patch_lz_group(
    blk: bytearray,
    orig_blk: bytes,
    gname: str,
    chr_base: int,
    max_tiles: int,
    all_tmaps: tuple[int, ...],
    members: list[tuple[str, tuple[int, ...]]],
    rows_map: dict[str, dict],
    texts: dict[str, str],
) -> None:
    """Re-import a group of BG1/BG2 graphics rows into one LZ block CHR bank + tilemap(s),
    preserving all externally referenced tiles and deduplicating redrawn tiles into freed/free slots."""
    # 1. Collect all tilemap cell byte offsets belonging to the rows in this group
    rect_cells: set[int] = set()
    rect_tiles: set[int] = set()
    for rid, target_tms in members:
        r = rows_map[rid]
        for tm in target_tms:
            for cy in range(r["h"] // 8):
                for cx in range(r["w"] // 8):
                    m_off = tm + (((r["y"] // 8 + cy) * 32) + (r["x"] // 8 + cx)) * 2
                    rect_cells.add(m_off)
                    w = orig_blk[m_off] | (orig_blk[m_off + 1] << 8)
                    rect_tiles.add(w & 0x3FF)

    # 2. Find every tile referenced OUTSIDE our rects across all tilemaps sharing this CHR bank
    ext_tiles: set[int] = set()
    for tm in all_tmaps:
        for off in range(0, 0x800, 2):
            if tm + off in rect_cells:
                continue
            w = orig_blk[tm + off] | (orig_blk[tm + off + 1] << 8)
            ext_tiles.add(w & 0x3FF)

    # 3. Map external tile pixel bytes -> tile_id (so blank or unchanged art cells reuse them for free)
    tile_to_id: dict[bytes, int] = {}
    for t in sorted(ext_tiles):
        tb = bytes(orig_blk[chr_base + t * 32 : chr_base + (t + 1) * 32])
        tile_to_id.setdefault(tb, t)

    # 4. Allocatable pool: freed old-JP tiles first, then unused slots in [0, max_tiles)
    freed = sorted(rect_tiles - ext_tiles)
    unused = [t for t in range(max_tiles) if t not in ext_tiles and t not in rect_tiles]
    pool = freed + unused
    pool_pos = 0

    def alloc_tile(tb: bytes) -> int:
        nonlocal pool_pos
        if tb in tile_to_id:
            return tile_to_id[tb]
        if pool_pos >= len(pool):
            raise ValueError(f"gfx_import({gname}): tile pool overflow (> {len(pool)} slots)")
        tid = pool[pool_pos]
        pool_pos += 1
        tile_to_id[tb] = tid
        blk[chr_base + tid * 32 : chr_base + (tid + 1) * 32] = tb
        return tid

    # 5. Render each row from orig_blk, allocate its tiles, and rewrite every target tilemap cell
    for rid, target_tms in members:
        r = rows_map[rid]
        idx, pal = _read_tmap_rect(orig_blk, chr_base, target_tms[0], r["x"], r["y"], r["w"], r["h"], 4)
        out, out_pal, *_ = gfx.redraw_grid(r, texts[rid], idx, pal)
        tiles = fonts.canvas_to_tiles(out, bpp=4)
        cols = r["w"] // 8
        for cy in range(r["h"] // 8):
            for cx in range(cols):
                tid = alloc_tile(tiles[cy * cols + cx])
                cell_pal = out_pal[cy * 8][cx * 8] // 16
                for tm in target_tms:
                    m_off = tm + (((r["y"] // 8 + cy) * 32) + (r["x"] // 8 + cx)) * 2
                    orig_w = orig_blk[m_off] | (orig_blk[m_off + 1] << 8)
                    new_w = (orig_w & 0x2000) | (cell_pal << 10) | tid
                    blk[m_off] = new_w & 0xFF
                    blk[m_off + 1] = (new_w >> 8) & 0xFF


def apply_all_graphics(
    rom: bytearray,
    orig: bytes,
    log: list[str],
    put_fn: Callable[[bytearray, int, bytes, str, bytes, list[str]], None],
    fc000: bytearray,
    blk_plaza: bytearray,
    blk_plaza_orig: bytes,
    blk_map: bytearray,
    blk_map_orig: bytes,
    blk_res: bytearray,
    blk_res_orig: bytes,
    gfx_entries: list[dict],
) -> int:
    """Re-import all 21 English graphics redraws into raw ROM buffers and LZ blocks.
    Returns the number of graphics rows imported."""
    rows_map = gfx.rows()
    texts = {e["id"]: e.get("en", "") for e in gfx_entries}
    missing_en = [rid for rid in rows_map if not texts.get(rid)]
    if missing_en:
        raise ValueError(f"gfx_import: graphics rows missing English: {missing_en}")

    handled: set[str] = set()

    # 1. Title prompt (gfx_02_title_prompt) -> raw bank 09 (04CD71 + tile * 32)
    rid = "gfx_02_title_prompt"
    r = rows_map[rid]
    idx, pal = _read_fixed_grid(orig, TITLE_PROMPT_CHR, TITLE_PROMPT_TILES, 4, [0, 0])
    out, *_ = gfx.redraw_grid(r, texts[rid], idx, pal)
    ts = fonts.canvas_to_tiles(out, bpp=4)
    # Write as one contiguous slice $0B3..$0D6 (36 tiles = 1152 bytes at 04E3D1)
    title_buf = bytearray(orig[TITLE_PROMPT_CHR + 0x0B3 * 32 : TITLE_PROMPT_CHR + 0x0D7 * 32])
    for tr in range(2):
        for tc in range(18):
            t_id = TITLE_PROMPT_TILES[tr][tc]
            rel = (t_id - 0x0B3) * 32
            title_buf[rel : rel + 32] = ts[tr * 18 + tc]
    put_fn(rom, TITLE_PROMPT_CHR + 0x0B3 * 32, bytes(title_buf), f"gfx:{rid}", orig, log)
    handled.add(rid)

    # 2. Match first-move heading (gfx_11_hud_first_move) -> fc000 (2bpp, written by insert.py)
    rid = "gfx_11_hud_first_move"
    r = rows_map[rid]
    idx, pal = _read_fixed_grid(orig, 0x0FC000, HUD_FIRST_MOVE_TILES, 2, [4, 4])
    out, *_ = gfx.redraw_grid(r, texts[rid], idx, pal)
    ts = fonts.canvas_to_tiles(out, bpp=2)
    for tr in range(2):
        for tc in range(8):
            t_id = HUD_FIRST_MOVE_TILES[tr][tc]
            fc000[t_id * 16 : (t_id + 1) * 16] = ts[tr * 8 + tc]
    handled.add(rid)

    # 3. Match HUD Blue / Red (gfx_12_hud_blue, gfx_13_hud_red) -> raw 0F8000 (4bpp, 18 disjoint tiles)
    for rid, tgrid in (("gfx_12_hud_blue", HUD_BLUE_TILES), ("gfx_13_hud_red", HUD_RED_TILES)):
        r = rows_map[rid]
        idx, pal = _read_fixed_grid(orig, HUD_BG2_CHR, tgrid, 4, [0, 2, 2])
        out, *_ = gfx.redraw_grid(r, texts[rid], idx, pal, pal_map=HUD_PAL_MAP)
        ts = fonts.canvas_to_tiles(out, bpp=4)
        for tr in range(3):
            for tc in range(3):
                t_id = tgrid[tr][tc]
                put_fn(rom, HUD_BG2_CHR + t_id * 32, ts[tr * 3 + tc], f"gfx:{rid}:t{t_id:03X}", orig, log)
        handled.add(rid)

    # 4. Cat sprite "Out" sign + 2 tumbling frames -> 4 raw OBJ copies (080000/088000/090000/098000)
    for rid in ("gfx_17_cat_out_sign", "gfx_17b_cat_out_sign_turned", "gfx_17c_cat_out_sign_flipped"):
        r = rows_map[rid]
        _, off_hex, _, sub = r["dump"].split(":")
        rel_off = int(off_hex, 16) - CAT_OBJ_BASES[0]
        idx, pal = _read_obj_sheet_rect(orig, CAT_OBJ_BASES[0] + rel_off, r["x"], r["y"], r["w"], r["h"], int(sub))
        out, *_ = gfx.redraw_grid(r, texts[rid], idx, pal)
        tx0, tx1 = r["x"] // 8, (r["x"] + r["w"] - 1) // 8
        ty0, ty1 = r["y"] // 8, (r["y"] + r["h"] - 1) // 8
        # Build updated tile bytes for every touched (ty, tx), preserving pixels outside (x,y,w,h)
        patched_tiles: list[tuple[int, bytes]] = []
        for ty in range(ty0, ty1 + 1):
            for tx in range(tx0, tx1 + 1):
                tile_rel = rel_off + (ty * 16 + tx) * 32
                px = _decode_tile(orig, CAT_OBJ_BASES[0] + tile_rel, 4)
                for yy in range(8):
                    sy = ty * 8 + yy
                    if r["y"] <= sy < r["y"] + r["h"]:
                        for xx in range(8):
                            sx = tx * 8 + xx
                            if r["x"] <= sx < r["x"] + r["w"]:
                                px[yy][xx] = out[sy - r["y"]][sx - r["x"]]
                patched_tiles.append((tile_rel, fonts.encode_4bpp_tile(px)))
        for bi, base in enumerate(CAT_OBJ_BASES):
            for tile_rel, tb in patched_tiles:
                put_fn(rom, base + tile_rel, tb, f"gfx:{rid}:copy{bi}", orig, log)
        handled.add(rid)

    # 5. LZ-compressed BG1/BG2 groups (053583, 06BA4E, 063B33)
    blk_mut = {"053583": blk_plaza, "06BA4E": blk_map, "063B33": blk_res}
    blk_orig = {"053583": blk_plaza_orig, "06BA4E": blk_map_orig, "063B33": blk_res_orig}
    for gname, blk_name, chr_base, max_tiles, all_tmaps, members in LZ_GROUPS:
        _patch_lz_group(
            blk_mut[blk_name], blk_orig[blk_name], gname, chr_base, max_tiles, all_tmaps, members, rows_map, texts
        )
        for rid, _ in members:
            handled.add(rid)

    unhandled = sorted(set(rows_map) - handled)
    if unhandled:
        raise AssertionError(f"gfx_import: rows in gfx/rows.tsv not imported: {unhandled}")
    return len(handled)
