"""Health report of every source → source_report.csv.

    python -m pipeline.check_sources [--only "The Hindu,Loksatta"] [--lang mr]
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import sys
import time
from collections import Counter
from pathlib import Path

from .collect import SourceResult, collect_all
from .config import load_settings, setup_logging


def write_report(results: list[SourceResult], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["source", "lang", "kind", "domain", "status", "method", "articles_24h", "new_this_pass",
                    "stale_skipped", "feeds_unchanged", "feeds_count", "seconds", "errors", "feeds_used"])
        for r in sorted(results, key=lambda r: (r.source.lang, not r.ok, r.source.name)):
            w.writerow([
                r.source.name, r.source.lang, r.source.kind, r.source.domain, "ok" if r.ok else "FAILED",
                r.method or ("unchanged" if r.not_modified else "-"), _total(r), len(r.items), r.stale,
                r.not_modified, len(r.feeds), f"{r.seconds:.1f}", " | ".join(dict.fromkeys(r.errors))[:600],
                " | ".join(r.feeds),
            ])


def _total(r: SourceResult) -> int:
    return r.in_window if r.in_window is not None else len(r.items)


def summarize(results: list[SourceResult]) -> str:
    total = len(results)
    ok = [r for r in results if r.ok]
    lines = [f"Sources working: {len(ok)}/{total} ({100 * len(ok) / max(total, 1):.0f}%)",
             f"Articles in the last 24h (all papers): {sum(_total(r) for r in results)}"
             f"  ·  fetched this run: {sum(len(r.items) for r in results)}"]
    by_method = Counter(m for r in ok for m in r.methods)
    lines.append("Methods used: " + ", ".join(f"{m}={n} papers" for m, n in by_method.most_common()))
    for lang in ("en", "hi", "mr"):
        sub = [r for r in results if r.source.lang == lang]
        lines.append(f"  {lang}: {sum(r.ok for r in sub)}/{len(sub)} ok, {sum(_total(r) for r in sub)} articles")
    top = sorted(results, key=_total, reverse=True)[:5]
    lines.append("Biggest: " + ", ".join(f"{r.source.name} {_total(r)}" for r in top))
    failed = [r for r in results if not r.ok]
    if failed:
        lines.append("Failed: " + ", ".join(r.source.name for r in failed))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--only", help="comma-separated source names")
    ap.add_argument("--lang", choices=["en", "hi", "mr"])
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    settings = load_settings()
    setup_logging(settings)
    sources = settings.load_sources()
    if args.only:
        wanted = {n.strip().lower() for n in args.only.split(",")}
        sources = [s for s in sources if s.name.lower() in wanted]
    if args.lang:
        sources = [s for s in sources if s.lang == args.lang]
    t0 = time.time()
    results = asyncio.run(collect_all(settings, sources))
    write_report(results, settings.report_file)
    print(summarize(results))
    print(f"Report: {settings.report_file}  ({time.time() - t0:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
