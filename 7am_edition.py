#!/usr/bin/env python
"""7AM Edition — fetch all the news once, then show it on the website. No LLM.

    python 7am_edition.py                fetch every paper's news, group it, write the data for the website
    python 7am_edition.py --serve        …and then start the website at http://localhost:3000
    python 7am_edition.py --serve-only   start the website with the data already fetched

Summaries are the first ~50 words of each article; labels (type, section, exam tag) come from rules.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
VENV_PY = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
WEB = ROOT / "web"
NPM = "npm.cmd" if os.name == "nt" else "npm"


def ensure_venv() -> None:
    """Re-run this script inside .venv (creating it and installing requirements on first use)."""
    if Path(sys.prefix).resolve() == VENV.resolve():
        return
    if not VENV_PY.exists():
        if sys.version_info < (3, 11):
            sys.exit("Python 3.11+ is required (3.12 recommended).")
        print("First run: creating .venv and installing requirements (a few minutes)…", flush=True)
        subprocess.check_call([sys.executable, "-m", "venv", str(VENV)])
        subprocess.check_call([str(VENV_PY), "-m", "pip", "install", "-q", "--upgrade", "pip"])
        subprocess.check_call([str(VENV_PY), "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements.txt")])
    sys.exit(subprocess.call([str(VENV_PY), str(Path(__file__).resolve()), *sys.argv[1:]]))


def keep_awake() -> None:
    """Stop Windows from sleeping mid-run. The first run of a day takes ~30 min (every new article is
    embedded), longer than the idle-sleep timer; released automatically when the process exits."""
    if os.name == "nt":
        import ctypes
        ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
        ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)


def fetch_all() -> dict:
    import asyncio

    from pipeline.config import load_settings, setup_logging
    from pipeline.run import print_summary, run_pipeline

    keep_awake()
    settings = load_settings(llm_provider="none")
    setup_logging(settings)
    stats = asyncio.run(run_pipeline(settings, samples=0))
    print_summary(stats)
    (settings.data_dir / "last_run.json").write_text(
        json.dumps({k: v for k, v in stats.items() if not k.startswith("_")}, indent=2, ensure_ascii=False,
                   default=str), encoding="utf-8")
    return stats


def serve_web() -> int:
    if shutil.which(NPM) is None:
        print("Node.js/npm not found — install Node.js 20+ to run the website.")
        return 1
    # started hidden (Task Scheduler / pythonw): don't open console windows for npm/node
    hidden = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" and sys.stdout is None else {}
    if not (WEB / "node_modules").exists():
        subprocess.check_call([NPM, "install"], cwd=WEB, **hidden)
    subprocess.check_call([NPM, "run", "build"], cwd=WEB, **hidden)
    print("\nWebsite: http://localhost:3000   (Ctrl+C to stop)\n", flush=True)
    try:
        return subprocess.call([NPM, "run", "start"], cwd=WEB, **hidden)
    except KeyboardInterrupt:
        return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="7AM Edition — fetch all the news once and show it on the website.")
    ap.add_argument("--serve", action="store_true", help="after fetching, start the website")
    ap.add_argument("--serve-only", action="store_true", help="only start the website (no fetching)")
    args = ap.parse_args()

    ensure_venv()
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    os.environ["LLM_PROVIDER"] = "none"  # wins over .env: this script never calls an LLM
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if not args.serve_only:
        fetch_all()
    if args.serve or args.serve_only:
        return serve_web()
    print("\nNext: python 7am_edition.py --serve-only   → http://localhost:3000")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
