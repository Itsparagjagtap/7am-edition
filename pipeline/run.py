"""One full pipeline run:  python -m pipeline.run

Flags:
  --offline            force LLM_PROVIDER=none for this run
  --skip-collect       reuse articles already in data/7am_edition.db (no feed fetching)
  --until STAGE        stop after: collect | cluster | analyze  (default: export)
  --max-stories N      cards in the edition (default MAX_STORIES)
  --samples N          print N sample clusters (default 5)
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
import time
from collections import Counter
from datetime import datetime, timezone

from . import rules
from .check_sources import summarize, write_report
from .classify_summarize import analyze_clusters, choose_primary, extraction_candidates
from .collect import collect_all, other_script
from .config import Settings, load_settings, setup_logging
from .db import DB
from .dedupe_cluster import build_clusters, describe, sample_clusters, select_clusters
from .export import (available_icons, build_story, edition_date, ensure_favicons, write_edition,
                     write_search_index)
from .extract import HAVE_TRAFILATURA, extract_articles
from .llm import make_llm
from .net import Http

log = logging.getLogger("7am.run")


async def collect_into_db(settings: Settings, sources: list, http: Http, db: DB, stats: dict) -> list:
    """Fetch everything from every paper, store it, and report per-paper totals for the window."""
    t = time.time()
    results = await collect_all(settings, sources, http, known=db.known_hashes(), conditional=True)
    items = [a for r in results for a in r.items]
    db.upsert_articles(items)
    window = db.counts_by_source(settings.hours_window)
    for r in results:
        r.in_window = window.get(r.source.name, 0)
    write_report(results, settings.report_file)
    ok = [r for r in results if r.ok]
    methods = Counter(m for r in ok for m in (r.methods or ["unchanged since last run"]))
    stats.update(sources_total=len(results), sources_ok=len(ok),
                 sources_failed=[r.source.name for r in results if not r.ok],
                 by_method=dict(methods), articles_collected=len(items),
                 articles_24h_all_papers=sum(window.values()), http_requests=http.requests,
                 not_modified=http.not_modified, collect_seconds=round(time.time() - t, 1))
    stats["_summary"] = summarize(results)
    return items


async def run_pipeline(settings: Settings, *, skip_collect: bool = False, until: str = "export",
                       samples: int = 5, http: Http | None = None, quiet: bool = False) -> dict:
    t0 = time.time()
    say = (lambda *a: None) if quiet else (lambda *a: print(*a, flush=True))
    stats: dict = {"started_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    db = DB(settings.db_path)
    run_id = db.start_run()
    own_http = http is None
    http = http or Http(settings)
    try:
        sources = [s for s in settings.load_sources() if s.enabled]
        fresh_by_hash = {}
        # ---------------------------------------------------------------- 1. collect
        if not skip_collect:
            say(f"[1/5] Collecting everything from {len(sources)} sources…")
            items = await collect_into_db(settings, sources, http, db, stats)
            fresh_by_hash = {a.url_hash: a for a in items}
            say(stats.pop("_summary"))
        if until == "collect":
            return stats

        # ---------------------------------------------------------------- 2/3. cluster
        articles = db.recent_articles(settings.hours_window)
        articles = [fresh_by_hash.get(a.url_hash, a) for a in articles]  # keep in-memory feed text
        enabled = {s.name for s in sources}  # a paper switched off in sources.json disappears at once
        articles = [a for a in articles if a.source_name in enabled
                    and not rules.is_junk(a.url, a.title) and not other_script(a.title)]
        stats["articles_in_window"] = len(articles)
        say(f"[2/5] Clustering {len(articles)} articles from the last {settings.hours_window}h…")
        t = time.time()
        clusters, embedder = build_clusters(articles, settings, db=db)
        multi = [c for c in clusters if c.coverage_count > 1]
        cross = [c for c in multi if len(c.langs) > 1]
        stats.update(embedder=embedder, clusters=len(clusters), multi_paper_clusters=len(multi),
                     cross_language_clusters=len(cross))
        say(f"      {len(clusters)} clusters ({len(multi)} covered by 2+ papers, {len(cross)} cross-language) "
            f"via {embedder} in {time.time() - t:.0f}s")
        if samples:
            say("      Sample clusters:")
            for c in sample_clusters(clusters, samples):
                say("      " + describe(c).replace("\n", "\n      "))
        if until == "cluster":
            return stats

        selected = select_clusters(clusters, settings.max_stories)
        say(f"[3/5] Extracting text for {len(selected)} selected stories "
            f"({'trafilatura' if HAVE_TRAFILATURA else 'built-in extractor'})…")
        cands = extraction_candidates(selected)
        n_text = await extract_articles(http, cands)
        for c in selected:
            c.primary = choose_primary(c)
        stats.update(selected=len(selected), extraction_attempts=len(cands), extraction_ok=n_text)

        # ---------------------------------------------------------------- 4. analyze
        llm = make_llm(settings)
        say(f"[4/5] Summarising + classifying with provider={llm.provider} {llm.model}…")
        try:
            analysed, astats = await analyze_clusters(selected, llm, db, settings)
        finally:
            await llm.aclose()
        stats.update(llm_provider=astats.provider, llm_model=astats.model, llm_calls=astats.llm_calls,
                     llm_stories=astats.stories_by_llm, llm_cache_hits=astats.cache_hits,
                     offline_stories=astats.offline, llm_failures=astats.failures,
                     llm_quota_exhausted=astats.quota_exhausted)
        if astats.errors:
            stats["llm_errors_sample"] = astats.errors[:5]
        if until == "analyze":
            stats["_analysed"] = analysed
            return stats

        # ---------------------------------------------------------------- 5. export
        say("[5/5] Exporting edition…")
        try:
            new_icons = await ensure_favicons(http, settings)
        except Exception as e:  # icons are cosmetic
            log.warning("favicons skipped: %s", e)
            new_icons = 0
        icons = available_icons(settings)
        natives = {s.name: s.native for s in sources}
        stories = [build_story(c, a, by, icons, natives) for c, a, by in analysed]
        exam = sum(1 for s in stories if s.exam.relevant)
        stats.update(stories=len(stories), exam_stories=exam, new_favicons=new_icons,
                     duration_s=round(time.time() - t0, 1))
        public_stats = {k: v for k, v in stats.items() if not k.startswith("_") and k != "llm_errors_sample"}
        date = edition_date(settings)
        story_of = {a.url_hash: c.key for c, _, _ in analysed for a in c.articles}
        search_path = write_search_index(articles, story_of, settings, date, icons)
        path = write_edition(stories, settings, public_stats, date=date)
        stats.update(edition_path=str(path), search_index_path=str(search_path), searchable_articles=len(articles))
        return stats
    finally:
        stats.setdefault("duration_s", round(time.time() - t0, 1))
        db.purge()
        db.finish_run(run_id, {k: v for k, v in stats.items() if not k.startswith("_")})
        db.close()
        if own_http:
            await http.client.aclose()


def print_summary(stats: dict) -> None:
    lines = ["", "=" * 64, "7AM Edition — run summary", "=" * 64]
    if "sources_total" in stats:
        lines.append(f"Sources ok/failed : {stats['sources_ok']}/{stats['sources_total'] - stats['sources_ok']}"
                     f"  ({100 * stats['sources_ok'] / max(1, stats['sources_total']):.0f}% working)")
        lines.append(f"Methods           : {stats.get('by_method')}")
        lines.append(f"Fetched this run  : {stats.get('articles_collected')} articles "
                     f"({stats.get('http_requests', 0)} requests, {stats.get('not_modified', 0)} feeds unchanged, "
                     f"{stats.get('collect_seconds', 0)}s)")
        lines.append(f"All papers, 24h   : {stats.get('articles_24h_all_papers')} articles stored")
    for label, key in [("Articles (24h)", "articles_in_window"), ("Clusters", "clusters"),
                       ("Multi-paper", "multi_paper_clusters"), ("Cross-language", "cross_language_clusters"),
                       ("Stories exported", "stories"), ("Exam-relevant", "exam_stories")]:
        if key in stats:
            lines.append(f"{label:<18}: {stats[key]}")
    if "llm_provider" in stats:
        lines.append(f"LLM               : {stats['llm_provider']} {stats.get('llm_model', '')} — calls "
                     f"{stats.get('llm_calls', 0)}, cache hits {stats.get('llm_cache_hits', 0)}, "
                     f"offline {stats.get('offline_stories', 0)}, failures {stats.get('llm_failures', 0)}")
    if stats.get("edition_path"):
        lines.append(f"Edition           : {stats['edition_path']}")
    if stats.get("searchable_articles"):
        lines.append(f"Searchable        : {stats['searchable_articles']} articles from today's papers")
    lines.append(f"Time taken        : {stats.get('duration_s', 0)}s")
    print("\n".join(lines), flush=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Run the 7AM Edition pipeline once.")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--skip-collect", action="store_true")
    ap.add_argument("--until", choices=["collect", "cluster", "analyze", "export"], default="export")
    ap.add_argument("--max-stories", type=int)
    ap.add_argument("--samples", type=int, default=5)
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    overrides = {"max_stories": args.max_stories}
    if args.offline:
        overrides["llm_provider"] = "none"
    settings = load_settings(**overrides)
    setup_logging(settings, args.verbose)
    stats = asyncio.run(run_pipeline(settings, skip_collect=args.skip_collect, until=args.until,
                                     samples=args.samples))
    print_summary(stats)
    (settings.data_dir / "last_run.json").write_text(
        json.dumps({k: v for k, v in stats.items() if not k.startswith("_")}, indent=2, ensure_ascii=False,
                   default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
