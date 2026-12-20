"""Phase 8/9 QA tour runner for Asameshimae Nyanko (SNES), built on skill's pool.py.

    python -X utf8 tools/tour.py [--jp] [--jobs 6] [GROUP ...]
    python -X utf8 tools/tour.py --rom build/asameshimae_en.sfc --out work/qa/tour --cover work/qa/cover

Runs every cold-boot scene, option toggle, cat breed cycle, and string viewer (msgview T1/T2, topview, battleview)
in parallel via pool.py, writes textcover logs under --cover/<group>/<run>/log.txt (EN only), and assembles
readable contact sheets (full frames at --div 1, dialogue/text-box & graphics crops at --zoom 2) into --out/<group>.png.
Matching IDs in work/qa/tour/ and work/qa/tour_jp/ let vqa.py pair EN|JP side by side.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from skill import SKILL as _SKILL  # noqa: E402

SKILL = Path(_SKILL)
sys.path.append(str(SKILL / "scripts"))
import pool  # noqa: E402

EMU = SKILL / "scripts" / "emu.py"
SHEET = SKILL / "scripts" / "sheet.py"
WARP = ROOT / "tools" / "debug" / "warp.lua"
COVER = ROOT / "tools" / "debug" / "cover.lua"
DEFAULT_EN_ROM = ROOT / "build" / "asameshimae_en.sfc"
DEFAULT_JP_ROM = ROOT / "rom" / "Asameshimae Nyanko (Japan).sfc"

# Crop rects (x,y,w,h) on 256x224 SNES frame
BOX_BOTTOM = "64,164,128,52"     # prompt_box / top_box bottom window (purple border y=169..210)
BOX_BUBBLE = "8,16,104,56"       # battle speech bubble (top-left)
BOX_BMENU = "148,12,104,56"      # battle X/Y/B command menu (top-right)
BOX_CATS = "44,32,168,112"       # cat select plank + breed name
BOX_OPT = "8,126,240,84"         # options description / edit / preview box
BOX_MATCH = "0,24,256,192"       # full match UI (TIME, Set/Battle, roulette, board, Blue/Red HUD, bottom prompt)


def _shots_csv(start: int, step: int, count: int) -> str:
    return ",".join(str(start + i * step) for i in range(count))


# Run definitions: run_id -> (scene, frames, extra_vars, shots_csv_or_none)
RUNS: dict[str, tuple[str, int, list[str], str | None]] = {
    "title": ("title", 900, [], None),
    "plaza": ("plaza", 1300, [], None),
    "plaza_start": ("plaza_start", 1500, [], None),
    "password": ("password", 1900, [], None),
    "cats_all": ("cats_all", 1780, [], "1580,1625,1675,1725"),
    "cats_2p": ("cats_2p", 1500, [], None),
    "options": ("options", 1600, [], None),
    "options_edit": ("options_edit", 1800, [], None),
    "options_com_desc": ("options_com_desc", 1700, [], None),
    "options_com": ("options_com", 1800, [], None),
    "options_rules_desc": ("options_rules_desc", 1700, [], None),
    "options_rules": ("options_rules", 1800, [], None),
    "options_solo": ("options_solo", 1800, [], None),
    "options_return": ("options_return", 1900, [], None),
    "options_all": (
        "options_all",
        2860,
        [],
        "1625,1674,1723,1821,1870,1919,2002,2085,2134,2281,2330,2379,2462,2545,2594,2692,2741,2790",
    ),
    "map_s1": ("map_s1", 1800, [], None),
    "map_s2": ("map_s2", 1800, [], None),
    "map_s3": ("map_s3", 1800, [], None),
    "map_s4": ("map_s4", 1800, [], None),
    "map_s5": ("map_s5", 1800, [], None),
    "map_s6": ("map_s6", 1800, [], None),
    "map_s7": ("map_s7", 1800, [], None),
    "map_s8": ("map_s8", 1800, [], None),
    "map_final": ("map_final", 1800, [], None),
    "map_2p": ("map_2p", 1800, [], None),
    "match_s1": ("match_s1", 2500, [], None),
    "match_s2": ("match_s2", 2500, [], None),
    "match_s3": ("match_s3", 2500, [], None),
    "match_s4": ("match_s4", 2500, [], None),
    "match_s5": ("match_s5", 2500, [], None),
    "match_s6": ("match_s6", 2500, [], None),
    "match_s7": ("match_s7", 2500, [], None),
    "match_s8": ("match_s8", 2500, [], None),
    "match_final": ("match_final", 2500, [], None),
    "match_2p": ("match_2p", 2600, [], None),
    "roulette": ("roulette", 2500, [], None),
    "pause": ("pause", 2800, [], None),
    "quit_prompt": ("quit_prompt", 2800, [], None),
    "battle": ("battle", 3300, [], None),
    "msgview_t1": ("msgview", 3200, ["MSG_TABLE=1", "MSG_EVERY=45"], _shots_csv(2455, 45, 16)),
    "msgview_t2": ("msgview", 3200, ["MSG_TABLE=2", "MSG_EVERY=45"], _shots_csv(2455, 45, 16)),
    "topview": ("topview", 3200, ["MSG_EVERY=40"], _shots_csv(2460, 40, 17)),
    "battleview": ("battleview", 3210, ["MSG_EVERY=8"], _shots_csv(3126, 8, 8)),
    "cat_out": ("cat_out", 3060, [], "2910,2960,3010,3040"),
    "win": ("win", 4300, [], None),
    "lose": ("lose", 4300, [], None),
    "draw": ("draw", 4300, [], None),
    "win_next": ("win_next", 4500, [], None),
    "win_special": ("win_special", 4500, [], None),
    "lose_retry": ("lose_retry", 4500, [], None),
    "lose_quit": ("lose_quit", 4900, [], None),
    "win_2p": ("win_2p", 4000, [], None),
    "lose_2p": ("lose_2p", 4000, [], None),
    "draw_2p": ("draw_2p", 4000, [], None),
    "ending": ("ending", 5200, [], None),
    "credits_end": ("credits_end", 12500, [], None),
}

# Sheet group -> list of runs owned by that group (for cover/<group>/<run> layout and qa_gate.py scope)
GROUP_RUNS: dict[str, list[str]] = {
    "01_title_plaza": ["title", "plaza", "plaza_start", "password"],
    "02_cats": ["cats_all", "cats_2p"],
    "03_options_desc": [
        "options", "options_com_desc", "options_rules_desc",
        "options_solo", "options_return", "options_edit",
    ],
    "04_options_edit_com": ["options_all"],
    "05_options_edit_rules_solo": ["options_com", "options_rules"],
    "06_map_s1_s4": ["map_s1", "map_s2", "map_s3", "map_s4"],
    "07_map_s5_s8": ["map_s5", "map_s6", "map_s7", "map_s8"],
    "08_map_final_2p": ["map_final", "map_2p"],
    "09_match_ui": ["match_s1", "roulette", "match_2p", "pause", "quit_prompt", "battle"],
    "10_match_stages_1_6": ["match_s2", "match_s3", "match_s4", "match_s5"],
    "11_match_stages_7_9": ["match_s6", "match_s7", "match_s8", "match_final"],
    "12_prompt_box_p1_a": ["msgview_t1"],
    "13_prompt_box_p1_b": [],
    "14_prompt_box_p2_a": ["msgview_t2"],
    "15_prompt_box_p2_b": [],
    "16_top_box_pickups": ["topview"],
    "17_top_box_descs": [],
    "18_battle_bubbles_menu": ["battleview"],
    "19_results_1p": ["win", "lose", "draw", "win_next", "win_special", "lose_retry"],
    "20_results_2p_ending": ["win_2p", "lose_2p", "draw_2p", "lose_quit", "ending", "credits_end"],
    "21_gfx_zoomed_menus": [],
    "22_gfx_zoomed_match_results": ["cat_out"],
}

# Build reverse map: run_id -> owner group dir under runs_root
RUN_OWNER: dict[str, str] = {}
for _g, _rs in GROUP_RUNS.items():
    for _r in _rs:
        RUN_OWNER[_r] = _g


def _rom_sha1(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def _run_dir(runs_root: Path, run_id: str) -> Path:
    return runs_root / RUN_OWNER[run_id] / run_id


def _shot(runs_root: Path, run_id: str, frame: int | None = None) -> Path:
    d = _run_dir(runs_root, run_id)
    if frame is None:
        return d / "final.png"
    return d / f"f{frame:06d}.png"


def _run_sheet_cmd(imgs: list[Path], out: Path, cols: int, div: int = 1, crop: str | None = None, zoom: int | None = None) -> None:
    for p in imgs:
        if not p.is_file():
            raise FileNotFoundError(f"missing shot {p}")
    cmd = [sys.executable, "-X", "utf8", str(SHEET), *[str(p) for p in imgs], "--cols", str(cols), "--max", str(len(imgs)), "--out", str(out)]
    if crop:
        cmd += ["--crop", crop]
    if zoom:
        cmd += ["--zoom", str(zoom)]
    else:
        cmd += ["--div", str(div)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"sheet.py failed for {out.name}:\n{r.stdout}\n{r.stderr}")


def _crop_tmp(src: Path, rect: str, zoom: int, dst: Path) -> Path:
    r = subprocess.run(
        [sys.executable, "-X", "utf8", str(SHEET), str(src), "--crop", rect, "--zoom", str(zoom), "--out", str(dst)],
        cwd=ROOT, capture_output=True, text=True,
    )
    if r.returncode != 0:
        raise RuntimeError(f"crop failed {src} {rect}: {r.stderr}")
    return dst


def build_sheets(runs_root: Path, out_dir: Path, groups: list[str]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)

        def s(run_id: str, frame: int | None = None) -> Path:
            return _shot(runs_root, run_id, frame)

        if "01_title_plaza" in groups:
            _run_sheet_cmd([s("title"), s("plaza"), s("plaza_start"), s("password")], out_dir / "01_title_plaza.png", cols=2, div=1)

        if "02_cats" in groups:
            _run_sheet_cmd(
                [s("cats_all", 1580), s("cats_all", 1625), s("cats_all", 1675), s("cats_all", 1725), s("cats_2p")],
                out_dir / "02_cats.png", cols=2, crop=BOX_CATS, zoom=2,
            )

        if "03_options_desc" in groups:
            _run_sheet_cmd(
                [s("options"), s("options_com_desc"), s("options_rules_desc"), s("options_solo"), s("options_return"), s("options_edit")],
                out_dir / "03_options_desc.png", cols=2, crop=BOX_OPT, zoom=2,
            )

        if "04_options_edit_com" in groups:
            _run_sheet_cmd(
                [s("options_all", 1674), s("options_all", 1723), s("options_all", 1821),
                 s("options_all", 1870), s("options_all", 1919), s("options_all", 2085), s("options_all", 2134)],
                out_dir / "04_options_edit_com.png", cols=2, crop=BOX_OPT, zoom=2,
            )

        if "05_options_edit_rules_solo" in groups:
            _run_sheet_cmd(
                [s("options_com"), s("options_rules"), s("options_all", 2330), s("options_all", 2379),
                 s("options_all", 2545), s("options_all", 2594), s("options_all", 2692), s("options_all", 2741)],
                out_dir / "05_options_edit_rules_solo.png", cols=2, crop=BOX_OPT, zoom=2,
            )

        if "06_map_s1_s4" in groups:
            _run_sheet_cmd([s("map_s1"), s("map_s2"), s("map_s3"), s("map_s4")], out_dir / "06_map_s1_s4.png", cols=2, div=1)

        if "07_map_s5_s8" in groups:
            _run_sheet_cmd([s("map_s5"), s("map_s6"), s("map_s7"), s("map_s8")], out_dir / "07_map_s5_s8.png", cols=2, div=1)

        if "08_map_final_2p" in groups:
            _run_sheet_cmd([s("map_final"), s("map_2p")], out_dir / "08_map_final_2p.png", cols=2, div=1)

        if "09_match_ui" in groups:
            _run_sheet_cmd(
                [s("match_s1"), s("roulette"), s("match_2p"), s("pause"), s("quit_prompt")],
                out_dir / "09_match_ui.png", cols=1, crop=BOX_MATCH, zoom=2,
            )

        if "10_match_stages_1_6" in groups:
            _run_sheet_cmd(
                [s("match_s1"), s("match_s2"), s("match_s3"), s("match_s4"), s("match_s5")],
                out_dir / "10_match_stages_1_6.png", cols=1, crop=BOX_MATCH, zoom=2,
            )

        if "11_match_stages_7_9" in groups:
            _run_sheet_cmd(
                [s("match_s6"), s("match_s7"), s("match_s8"), s("match_final")],
                out_dir / "11_match_stages_7_9.png", cols=1, crop=BOX_MATCH, zoom=2,
            )

        if "12_prompt_box_p1_a" in groups:
            fs = [2455 + i * 45 for i in range(8)]
            _run_sheet_cmd([s("msgview_t1", f) for f in fs], out_dir / "12_prompt_box_p1_a.png", cols=2, crop=BOX_BOTTOM, zoom=2)

        if "13_prompt_box_p1_b" in groups:
            fs = [2455 + i * 45 for i in range(8, 16)]
            _run_sheet_cmd([s("msgview_t1", f) for f in fs], out_dir / "13_prompt_box_p1_b.png", cols=2, crop=BOX_BOTTOM, zoom=2)

        if "14_prompt_box_p2_a" in groups:
            fs = [2455 + i * 45 for i in range(8)]
            _run_sheet_cmd([s("msgview_t2", f) for f in fs], out_dir / "14_prompt_box_p2_a.png", cols=2, crop=BOX_BOTTOM, zoom=2)

        if "15_prompt_box_p2_b" in groups:
            fs = [2455 + i * 45 for i in range(8, 16)]
            _run_sheet_cmd([s("msgview_t2", f) for f in fs], out_dir / "15_prompt_box_p2_b.png", cols=2, crop=BOX_BOTTOM, zoom=2)

        if "16_top_box_pickups" in groups:
            fs = [2460 + i * 40 for i in range(8)]
            _run_sheet_cmd([s("topview", f) for f in fs], out_dir / "16_top_box_pickups.png", cols=2, crop=BOX_BOTTOM, zoom=2)

        if "17_top_box_descs" in groups:
            fs = [2460 + i * 40 for i in range(8, 17)]
            _run_sheet_cmd([s("topview", f) for f in fs], out_dir / "17_top_box_descs.png", cols=3, crop=BOX_BOTTOM, zoom=2)

        if "18_battle_bubbles_menu" in groups:
            fs = [3126 + i * 8 for i in range(8)]
            tiles = [_crop_tmp(s("battleview", f), BOX_BUBBLE, 2, tmp / f"bb_{i}.png") for i, f in enumerate(fs)]
            tiles.append(_crop_tmp(s("battle"), BOX_BMENU, 2, tmp / "bmenu.png"))
            _run_sheet_cmd(tiles, out_dir / "18_battle_bubbles_menu.png", cols=3, div=1)

        if "19_results_1p" in groups:
            _run_sheet_cmd(
                [s("win"), s("lose"), s("draw"), s("win_next"), s("win_special"), s("lose_retry")],
                out_dir / "19_results_1p.png", cols=3, div=1,
            )

        if "20_results_2p_ending" in groups:
            _run_sheet_cmd(
                [s("win_2p"), s("lose_2p"), s("draw_2p"), s("lose_quit"), s("ending"), s("credits_end")],
                out_dir / "20_results_2p_ending.png", cols=3, div=1,
            )

        if "21_gfx_zoomed_menus" in groups:
            # Zoomed 2x cold-boot crops of gfx_02..gfx_10 (all menu/title/plaza/options/map redrawn graphics)
            crops = [
                (s("title"), "48,152,160,32", "g02_title_prompt"),
                (s("plaza"), "192,72,64,72", "g03_plaza_graffiti"),
                (s("options"), "8,8,240,40", "g04_opt_heading"),
                (s("options"), "16,40,224,88", "g05_09_opt_btns"),
                (s("map_s1"), "48,16,160,32", "g10_map_banner"),
                (s("quit_prompt"), "64,64,128,64", "quit_zoom"),
            ]
            tiles = [_crop_tmp(src, rect, 2, tmp / f"{name}.png") for src, rect, name in crops]
            _run_sheet_cmd(tiles, out_dir / "21_gfx_zoomed_menus.png", cols=2, div=1)

        if "22_gfx_zoomed_match_results" in groups:
            # Zoomed 2x cold-boot crops of gfx_11..gfx_13, gfx_17/17b (cat Out sign, 3x zoom), gfx_18..gfx_22
            cat_mid = s("cat_out", 2910)
            cat_end = s("cat_out", 3040)
            crops = [
                (s("roulette"), "72,64,128,56", "g11_first_move", 2),
                (s("match_s1"), "8,144,64,64", "g12_hud_blue", 2),
                (s("match_s1"), "184,144,64,64", "g13_hud_red", 2),
                (s("win_next"), "8,16,240,104", "g18_19_win_next_pw", 2),
                (s("win_special"), "8,16,240,104", "g18b_win_special", 2),
                (s("lose_retry"), "8,16,240,104", "g20_22_lose_retry", 2),
                (cat_mid, "100,96,64,48", "g17_cat_out_tumble", 3),
                (cat_end, "100,96,64,48", "g17_cat_out_landed", 3),
            ]
            tiles = [_crop_tmp(src, rect, z, tmp / f"{name}.png") for src, rect, name, z in crops]
            _run_sheet_cmd(tiles, out_dir / "22_gfx_zoomed_match_results.png", cols=2, div=1)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("groups", nargs="*", help="sheet group names to run (default: all)")
    ap.add_argument("--jp", action="store_true", help="run JP reference tour into work/qa/tour_jp")
    ap.add_argument("--rom", type=Path, default=None, help="ROM to tour")
    ap.add_argument("--out", type=Path, default=None, help="output directory for contact sheets")
    ap.add_argument("--cover", type=Path, default=None, help="runs + coverage log directory")
    ap.add_argument("--jobs", type=int, default=6, help="parallel emulators (capped by pool.py)")
    ap.add_argument("--force", action="store_true", help="rerun even if marker matches ROM sha1")
    a = ap.parse_args(argv)

    rom = a.rom or (DEFAULT_JP_ROM if a.jp else DEFAULT_EN_ROM)
    out_dir = a.out or (ROOT / ("work/qa/tour_jp" if a.jp else "work/qa/tour"))
    runs_root = a.cover or (ROOT / ("work/qa/tour_jp_runs" if a.jp else "work/qa/cover"))
    if not rom.is_file():
        sys.exit(f"missing ROM: {rom}")

    groups = a.groups or list(GROUP_RUNS.keys())
    unknown = [g for g in groups if g not in GROUP_RUNS]
    if unknown:
        sys.exit(f"unknown group(s): {', '.join(unknown)}")

    # Expand dependencies: groups that reuse runs from another group need those runs to exist
    deps = {
        "05_options_edit_rules_solo": ["options_all"],
        "10_match_stages_1_6": ["match_s1"],
        "13_prompt_box_p1_b": ["msgview_t1"],
        "15_prompt_box_p2_b": ["msgview_t2"],
        "17_top_box_descs": ["topview"],
        "18_battle_bubbles_menu": ["battle"],
        "21_gfx_zoomed_menus": ["title", "plaza", "options", "map_s1", "quit_prompt"],
        "22_gfx_zoomed_match_results": ["roulette", "match_s1", "win_next", "win_special", "lose_retry"],
    }
    needed_runs: list[str] = []
    for g in groups:
        for r in GROUP_RUNS[g] + deps.get(g, []):
            if r not in needed_runs:
                needed_runs.append(r)

    rom_hash = _rom_sha1(rom)
    warp_hash = _rom_sha1(WARP)
    cover_hash = _rom_sha1(COVER) if not a.jp else "jp"

    if not a.jp:
        runs_root.mkdir(parents=True, exist_ok=True)
        strings_src = ROOT / "build" / "strings.tsv"
        if strings_src.is_file():
            shutil.copy2(strings_src, runs_root / "strings.tsv")

    def run_key(run_id: str) -> str:
        scene, frames, evars, shots = RUNS[run_id]
        return f"{rom_hash}:{warp_hash}:{cover_hash}:{scene}:{frames}:{','.join(evars)}:{shots}"

    def run_one(run_id: str) -> int:
        scene, frames, evars, shots = RUNS[run_id]
        d = _run_dir(runs_root, run_id)
        d.mkdir(parents=True, exist_ok=True)
        cmd = [
            sys.executable, "-X", "utf8", str(EMU), str(rom),
            "--out", str(d),
            "--script", str(WARP),
            "--var", f"SCENE='{scene}'",
            "--frames", str(frames),
        ]
        if not a.jp:
            cmd += ["--script", str(COVER)]
        for ev in evars:
            cmd += ["--var", ev]
        if shots:
            cmd += ["--shots", shots]
        return pool.run_cmd(cmd, d / "emu_run.log", timeout=240)

    print(f"touring {len(needed_runs)} runs on {rom.name} (sha1 {rom_hash[:8]}) -> {out_dir}")
    res = pool.run_pool(
        needed_runs,
        run_one,
        workers=a.jobs,
        key=None if a.force else run_key,
        marker=lambda r: _run_dir(runs_root, r) / ".tour_done",
        retries=1,
        cost=lambda r: RUNS[r][1],
    )
    bad = {r: st for r, st in res.items() if st not in ("ok", "skipped")}
    ok_n = sum(1 for st in res.values() if st == "ok")
    skip_n = sum(1 for st in res.values() if st == "skipped")
    print(f"runs: {ok_n} ok, {skip_n} skipped, {len(bad)} failed")
    if bad:
        for r, st in sorted(bad.items()):
            print(f"  FAIL {r}: {st}", file=sys.stderr)
        return 1

    build_sheets(runs_root, out_dir, groups)
    print(f"built {len(groups)} contact sheets in {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
