"""Step 4 · Classify + summarise each story cluster (one LLM call per cluster, cached)."""
from __future__ import annotations

import asyncio
import hashlib
import logging
from dataclasses import dataclass, field

from . import rules
from .config import Settings
from .db import DB
from .dedupe_cluster import Cluster
from .llm import LLMClient, LLMError, OfflineClient, QuotaExhausted
from .llm.base import PROMPT_VERSION
from .llm.offline import analyze_offline
from .models import Article, StoryAnalysis

log = logging.getLogger("7am.classify")

MAX_TEXT_CHARS = 5000


def choose_primary(c: Cluster) -> Article:
    """Prefer the longest text from a print paper; otherwise the longest text overall."""
    def score(a: Article):
        words = len(a.best_text.split())
        return (a.kind == "print" and words >= 120, a.method != "google_news", words, a.kind == "print")

    return max(c.articles, key=score)


def extraction_candidates(clusters: list[Cluster]) -> list[Article]:
    """Up to 3 primary candidates per cluster + the best article in each other language."""
    out: list[Article] = []
    for c in clusters:
        ranked = sorted(c.articles, key=lambda a: (a.kind == "print", a.method != "google_news",
                                                   len(a.best_text)), reverse=True)
        out.extend(ranked[:3])
        seen_langs = {ranked[0].lang}
        for a in ranked[3:]:
            if a.lang not in seen_langs:
                out.append(a)
                seen_langs.add(a.lang)
    return list({id(a): a for a in out}.values())


def build_payload(c: Cluster) -> dict:
    p = c.primary or choose_primary(c)
    hint = rules.content_type_hint(p.url, p.title, p.categories)
    section = rules.section_for(p.url, p.title, p.snippet, p.categories)
    by_lang: dict[str, dict] = {}
    for a in sorted(c.articles, key=lambda a: (a is p, len(a.best_text)), reverse=True):
        if a.lang not in by_lang:
            by_lang[a.lang] = {"source": a.source_name, "title": a.title, "text": a.best_text[:MAX_TEXT_CHARS],
                               "snippet": a.snippet}
    others = [{"source": a.source_name, "lang": a.lang, "title": a.title} for a in c.articles if a is not p]
    return {
        "primary": {"source": p.source_name, "lang": p.lang, "url": p.url, "title": p.title,
                    "text": p.best_text[:MAX_TEXT_CHARS], "snippet": p.snippet},
        "others": others,
        "by_lang": by_lang,
        "hints": {"content_type": hint, "section": section, "categories": p.categories[:6],
                  "official": "pib" in p.source_name.lower()},
    }


def cache_key(provider: str, c: Cluster) -> str:
    p = c.primary or choose_primary(c)
    return hashlib.sha1(f"{provider}|{PROMPT_VERSION}|{p.url_hash}".encode()).hexdigest()


@dataclass
class AnalyzeStats:
    provider: str = "none"
    model: str = ""
    llm_calls: int = 0
    stories_by_llm: int = 0
    cache_hits: int = 0
    offline: int = 0
    failures: int = 0
    quota_exhausted: bool = False
    errors: list[str] = field(default_factory=list)


async def analyze_clusters(clusters: list[Cluster], llm: LLMClient, db: DB | None,
                           settings: Settings) -> tuple[list[tuple[Cluster, StoryAnalysis, str]], AnalyzeStats]:
    stats = AnalyzeStats(provider=llm.provider, model=llm.model)
    use_llm = not isinstance(llm, OfflineClient)
    sem = asyncio.Semaphore(2)
    budget = {"left": settings.llm_max_calls}
    results: list[tuple[Cluster, StoryAnalysis, str] | None] = [None] * len(clusters)

    async def one(i: int, c: Cluster) -> None:
        payload = build_payload(c)
        if use_llm and not stats.quota_exhausted:
            key = cache_key(llm.provider, c)
            cached = db.cache_get(key) if db else None
            if cached:
                try:
                    results[i] = (c, StoryAnalysis.model_validate(cached), llm.provider)
                    stats.cache_hits += 1
                    return
                except ValueError:
                    pass
            if budget["left"] > 0:
                budget["left"] -= 1
                async with sem:
                    if not stats.quota_exhausted:
                        try:
                            before = llm.calls
                            analysis = await llm.analyze(payload)
                            stats.llm_calls += llm.calls - before
                            stats.stories_by_llm += 1
                            if db:
                                db.cache_put(key, llm.provider, llm.model,
                                             analysis.model_dump(exclude={"summary_lang"}))
                            results[i] = (c, analysis, llm.provider)
                            return
                        except QuotaExhausted as e:
                            stats.quota_exhausted = True
                            stats.errors.append(str(e))
                            log.warning("%s — remaining stories use offline mode", e)
                        except (LLMError, Exception) as e:  # one bad story must not sink the run
                            stats.failures += 1
                            stats.errors.append(f"{type(e).__name__}: {str(e)[:160]}")
                            log.warning("LLM failed for %s: %s", payload["primary"]["url"], e)
        results[i] = (c, analyze_offline(payload), "offline")
        stats.offline += 1

    await asyncio.gather(*(one(i, c) for i, c in enumerate(clusters)))
    stats.model = llm.model
    return [r for r in results if r is not None], stats
