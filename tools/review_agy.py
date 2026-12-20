"""One read-only review through the Antigravity CLI (`agy`), the harness's review agent (D8), for runs without
subagents. Same contract as the skill's review_agent.py, which has no antigravity backend:

    python -X utf8 tools/review_agy.py MODEL --out FILE [--image PNG ..] < prompt.md

MODEL is an `agy models` id (e.g. gemini-4-neon-high). The prompt comes on stdin; the reviewer runs in plan mode
(read-only) and its final message is written to --out (deleted first; exit 1 if the reply is empty).
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("model")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--image", type=Path, action="append", default=[])
    ap.add_argument("--timeout", type=int, default=1800)
    a = ap.parse_args(argv)
    prompt = sys.stdin.buffer.read().decode("utf-8")
    if a.image:  # agy reads files from the workspace: name them in the prompt
        prompt += "\n\nLook at these image files (open each one):\n" + "\n".join(str(p.resolve()) for p in a.image)
    a.out.unlink(missing_ok=True)
    exe = shutil.which("agy") or "agy"
    # shortcut: prompt passed as one argument (agy.exe is native, so newlines survive; Windows caps it near 32 KB)
    r = subprocess.run([exe, "-p", prompt, "--model", a.model, "--mode", "plan", "--output-format", "text",
                        "--dangerously-skip-permissions"],
                       capture_output=True, timeout=a.timeout, cwd=Path(__file__).resolve().parent.parent)
    out = r.stdout.decode("utf-8", "replace").strip()
    if r.returncode or not out:
        sys.stderr.write(r.stderr.decode("utf-8", "replace")[-2000:])
        print(f"agy exit {r.returncode}, {len(out)} chars", file=sys.stderr)
        if not out:
            return 1
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(out + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {a.out} ({len(out)} chars, model {a.model})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
