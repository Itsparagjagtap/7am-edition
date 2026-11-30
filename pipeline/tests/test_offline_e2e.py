"""Offline mode end-to-end: mock newspapers → collect → cluster → summarise (no key) → export JSON."""
import asyncio
import csv
import json

from pipeline.check_sources import write_report
from pipeline.collect import collect_all
from pipeline.models import Edition
from pipeline.net import Http
from pipeline.run import run_pipeline


def test_offline_pipeline_end_to_end(settings, transport):
    async def go():
        async with Http(settings, transport=transport) as http:
            return await run_pipeline(settings, http=http, samples=0, quiet=True)

    stats = asyncio.run(go())

    assert stats["sources_total"] == 6 and stats["sources_ok"] == 5
    assert stats["sources_failed"] == ["Blocked Daily"]
    assert stats["by_method"]["sitemap"] == 2  # Herald (news sitemap, on top of RSS) + Sitemap Daily
    assert stats["llm_provider"] == "none" and stats["offline_stories"] == stats["stories"]

    latest = settings.editions_dir / "latest.json"
    dated = settings.editions_dir / f"{stats['edition_path'][-15:-5]}.json"
    assert latest.exists() and dated.exists()
    edition = Edition.model_validate(json.loads(latest.read_text(encoding="utf-8")))
    assert edition.stories, "edition must contain stories"

    # the two English RBI reports are one card covered by 2 papers, sorted first
    top = edition.stories[0]
    assert top.coverage_count >= 2
    assert "repo" in top.headline.en.lower()
    assert top.primary.url.startswith("https://") and "utm_" not in top.primary.url
    assert {o.source for o in top.also_covered_by} | {top.primary.source} >= {"Test Times", "Daily Test Herald"}

    counts = [s.coverage_count for s in edition.stories]
    assert counts == sorted(counts, reverse=True)

    for s in edition.stories:
        assert s.content_type in {"News", "Opinion", "Editorial", "Explainer", "Interview", "Analysis"}
        assert 1 <= len(s.summary.en.split()) <= 62
        assert set(s.summary_lang) == {"en", "hi", "mr"}

    # extracted article text → a real ~50-word summary for the RBI card
    assert 40 <= len(top.summary.en.split()) <= 60
    # editorial detected from the URL pattern; opinion from /opinion/columns/
    types = {s.primary.url.rsplit("/", 1)[-1]: s.content_type for s in edition.stories}
    assert types.get("rural-roads") == "Editorial"
    assert types.get("monsoon-forecast-789.cms") == "Opinion"
    # junk and stale items never reach the edition
    assert not any("horoscope" in s.primary.url or "old-bridge" in s.primary.url for s in edition.stories)
    # exam tagging: RBI story is Economy-relevant; the T20 result is not
    assert top.exam.relevant and top.exam.subject == "Economy"
    t20 = [s for s in edition.stories if "t20" in s.primary.url]
    assert t20 and not t20[0].exam.relevant

    index = json.loads((settings.editions_dir / "index.json").read_text(encoding="utf-8"))
    assert index["editions"][0]["stories"] == len(edition.stories)

    # full-day search index: every collected article, every paper (incl. failed ones with a reason)
    search = json.loads(next(settings.editions_dir.glob("*.search.json")).read_text(encoding="utf-8"))
    assert len(search["articles"]) == stats["searchable_articles"] >= len(edition.stories)
    papers = {p["name"]: p for p in search["papers"]}
    assert papers["Test Batmya"]["ok"] and papers["Test Batmya"]["count"] == 3
    assert not papers["Blocked Daily"]["ok"] and papers["Blocked Daily"]["note"] == "site blocks automated readers"
    # rows are [title, paper#, url-or-path, published_epoch, card_id?]
    metro = [a for a in search["articles"] if a[2].endswith("/pune/metro-line")]
    assert metro and search["papers"][metro[0][1]]["name"] == "Test Batmya"
    # the feed-less paper's story (headline read from its page <head>) is searchable too
    assert any(a[0] == "New metro line opens in Pune today" for a in search["articles"])
    card_ids = {s.id for s in edition.stories}
    assert all(len(a) == 4 or a[4] in card_ids for a in search["articles"])
    for title, p, url, ts, *_ in search["articles"]:
        full = url if url.startswith("http") else search["papers"][p]["o"] + url
        assert full.startswith("https://") and title and ts > 0


def test_disabled_source_disappears_from_edition_and_search(settings, transport):
    async def go():
        async with Http(settings, transport=transport) as http:
            return await run_pipeline(settings, http=http, samples=0, quiet=True)

    asyncio.run(go())  # collect everything once
    sources = json.loads(settings.sources_file.read_text(encoding="utf-8"))
    for s in sources:
        if s["name"] == "Test Samachar":
            s["enabled"] = False
    settings.sources_file.write_text(json.dumps(sources), encoding="utf-8")
    asyncio.run(go())  # its articles are still in the DB, but must not be shown

    edition = json.loads((settings.editions_dir / "latest.json").read_text(encoding="utf-8"))
    refs = [r for s in edition["stories"] for r in [s["primary"], *s["also_covered_by"]]]
    assert refs and all(r["source"] != "Test Samachar" for r in refs)
    search = json.loads(next(settings.editions_dir.glob("*.search.json")).read_text(encoding="utf-8"))
    assert "Test Samachar" not in {p["name"] for p in search["papers"]}


def test_source_report_csv(settings, transport, tmp_path):
    async def go():
        async with Http(settings, transport=transport) as http:
            return await collect_all(settings, settings.load_sources(), http)

    results = asyncio.run(go())
    out = tmp_path / "report.csv"
    write_report(results, out)
    rows = list(csv.DictReader(out.open(encoding="utf-8-sig")))
    by = {r["source"]: r for r in rows}
    assert by["Test Batmya"]["method"] == "discovered"
    assert by["Blocked Daily"]["status"] == "FAILED" and "403" in by["Blocked Daily"]["errors"]
    assert int(by["Test Times"]["articles_24h"]) >= 3
    assert by["Daily Test Herald"]["method"] == "rss+sitemap"
