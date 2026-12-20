"""One-command check (pre-commit hook): every test in tests/, then batches check (or lint once phase 6 passes)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
steps = []
if (ROOT / "tests").is_dir():
    steps.append([sys.executable, "-X", "utf8", "-m", "pytest", "-q", "tests"])
if (ROOT / "script").is_dir() and (ROOT / "tools" / "batches.py").is_file():
    status = ROOT / "docs" / "status.json"
    p6 = False
    if status.is_file():
        phases = json.loads(status.read_text(encoding="utf-8")).get("phases", [])
        p6 = any(p.get("phase") == 6 and p.get("passes") for p in phases)
    steps.append([sys.executable, "-X", "utf8", "tools/batches.py", "lint" if p6 else "check"])
for cmd in steps:
    if subprocess.run(cmd, cwd=ROOT).returncode:
        sys.exit(f"check failed: {' '.join(cmd[3:])}")
print("check ok")
