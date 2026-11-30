"""Step 5 · Export the daily edition JSON for the web app (+ archive index, favicons)."""
from __future__ import annotations

import asyncio
import io
import json
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from .config import Settings
from .dedupe_cluster import Cluster
from .models import Article, Edition, SourceRef, Story, StoryAnalysis
from .net import FetchError, Http

log = logging.getLogger("7am.export")

DATE_FILE = re.compile(r"^\d{4}-\d{2}-\d{2}\.json$")
SEARCH_FILE = re.compile(r"^(\d{4}-\d{2}-\d{2})\.search\.json$")


def _iso(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z") if dt else None


def _ref(a: Article, icons: set[str] | None = None, natives: dict[str, str | None] | None = None) -> SourceRef:
    name = favicon_name(a.domain)
    icon = f"/favicons/{name}" if icons and name in icons else None
    return SourceRef(source=a.source_name, domain=a.domain, lang=a.lang, url=a.url, kind=a.kind, icon=icon,
                     native=(natives or {}).get(a.source_name))


def build_story(c: Cluster, analysis: StoryAnalysis, generated_by: str, icons: set[str] | None = None,
                natives: dict[str, str | None] | None = None) -> Story:
    p = c.primary or c.articles[0]
    others: list[SourceRef] = []
    seen = {p.source_name}
    for a in sorted(c.articles, key=lambda a: (a.kind != "print", a.published_at is None)):
        if a.source_name not in seen:
            seen.add(a.source_name)
            others.append(_ref(a, icons, natives))
    summary_lang = analysis.summary_lang or {"en": "en", "hi": "hi", "mr": "mr"}
    return Story(
        id=c.key,
        headline=analysis.headline,
        summary=analysis.summary,
        summary_lang=summary_lang,
        content_type=analysis.content_type,
        section=analysis.section,
        exam=analysis.exam,
        keywords=analysis.keywords,
        published_at=_iso(p.published_at or c.latest),
        primary=_ref(p, icons, natives),
        also_covered_by=others,
        coverage_count=c.coverage_count,
        generated_by=generated_by,
    )


def sort_stories(stories: list[Story]) -> list[Story]:
    return sorted(stories, key=lambda s: (s.coverage_count, s.published_at or ""), reverse=True)


def edition_date(settings: Settings, now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    return now.astimezone(ZoneInfo(settings.timezone)).strftime("%Y-%m-%d")


def write_edition(stories: list[Story], settings: Settings, stats: dict, date: str | None = None,
                  now: datetime | None = None) -> Path:
    now = now or datetime.now(timezone.utc)
    date = date or edition_date(settings, now)
    edition = Edition(
        date=date, generated_at=_iso(now), timezone=settings.timezone, llm_provider=stats.get("llm_provider", "none"),
        stats=stats, stories=sort_stories(stories),
    )
    out_dir = settings.editions_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    data = edition.model_dump(mode="json")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    path = out_dir / f"{date}.json"
    path.write_text(text, encoding="utf-8")
    (out_dir / "latest.json").write_text(text, encoding="utf-8")
    prune_and_index(settings, now)
    return path


def prune_and_index(settings: Settings, now: datetime | None = None) -> list[dict]:
    """Delete editions older than KEEP_DAYS and write editions/index.json for the archive screen."""
    now = now or datetime.now(timezone.utc)
    tz = ZoneInfo(settings.timezone)
    cutoff = (now.astimezone(tz) - timedelta(days=settings.keep_days)).strftime("%Y-%m-%d")
    entries = []
    for f in settings.editions_dir.glob("*.search.json"):
        m = SEARCH_FILE.match(f.name)
        if m and m.group(1) < cutoff:
            f.unlink(missing_ok=True)
    for f in sorted(settings.editions_dir.glob("*.json"), reverse=True):
        if not DATE_FILE.match(f.name):
            continue
        day = f.stem
        if day < cutoff:
            f.unlink(missing_ok=True)
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            stories = data.get("stories", [])
            entries.append({"date": day, "stories": len(stories),
                            "exam_stories": sum(1 for s in stories if s.get("exam", {}).get("relevant"))})
        except (json.JSONDecodeError, OSError):
            continue
    (settings.editions_dir / "index.json").write_text(json.dumps({"editions": entries}, ensure_ascii=False),
                                                      encoding="utf-8")
    return entries


# ----------------------------------------------------------------------------- search index


def friendly_reason(status: str, errors: str, stale: int = 0) -> str:
    """Turn a source_report.csv row into a short reader-facing note."""
    if status == "ok":
        return ""
    # ignore the Google News fallback: Google's robots.txt refuses it for every paper, so it says
    # nothing about the paper itself
    e = " | ".join(p for p in errors.split(" | ") if not p.startswith("google_news")).lower()
    if "redirects to" in e:
        return "site moved or closed"
    if "tls" in e or "certificate" in e:
        return "site's security certificate is broken"
    if "robots.txt" in e:
        return "site does not allow automated readers"
    if "403" in e or "401" in e:
        return "site blocks automated readers"
    if "timeout" in e or "http 5" in e or "kept failing" in e or "unreachable" in e:
        return "site not responding"
    return "no new stories in the last 24 hours"


def read_source_report(settings: Settings) -> dict[str, dict]:
    import csv

    try:
        with settings.report_file.open(encoding="utf-8-sig") as f:
            return {row["source"]: row for row in csv.DictReader(f)}
    except (FileNotFoundError, KeyError):
        return {}


def _origin(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


def write_search_index(articles: list[Article], story_of: dict[str, str], settings: Settings, date: str,
                       icons: set[str] | None = None) -> Path:
    """Everything collected today (not just the cards) so readers can search any story or newspaper.

    Kept small for phones: each article is a row [title, paper#, url, published_epoch, card_id?]; the url is
    stored as a path when it lives on the paper's usual origin ("o" on the paper). No snippets — titles,
    paper names and URL slugs (often English even for Hindi/Marathi sites) are what readers search by.
    """
    report = read_source_report(settings)
    sources = settings.load_sources()
    counts: dict[str, int] = {}
    origins: dict[str, dict[str, int]] = {}
    for a in articles:
        counts[a.source_name] = counts.get(a.source_name, 0) + 1
        o = origins.setdefault(a.source_name, {})
        o[_origin(a.url)] = o.get(_origin(a.url), 0) + 1
    papers, index_of = [], {}
    for src in sorted(sources, key=lambda s: (-counts.get(s.name, 0), s.name)):
        if not src.enabled:
            continue
        row = report.get(src.name, {})
        status = row.get("status", "ok" if counts.get(src.name) else "")
        ok = counts.get(src.name, 0) > 0
        name = favicon_name(src.domain)
        index_of[src.name] = len(papers)
        src_origins = origins.get(src.name, {})
        papers.append({
            "name": src.name, "native": src.native, "domain": src.domain, "lang": src.lang, "kind": src.kind,
            "icon": f"/favicons/{name}" if icons and name in icons else None,
            "o": max(src_origins, key=src_origins.get) if src_origins else f"https://{src.host}",
            "count": counts.get(src.name, 0), "ok": ok,
            "note": "" if ok else (friendly_reason("FAILED", row.get("errors", ""), int(row.get("stale_skipped") or 0))
                                   if status != "ok" else "no new stories in the last 24 hours"),
        })
    rows = []
    for a in sorted(articles, key=lambda a: a.published_at or a.collected_at or datetime.min.replace(tzinfo=timezone.utc),
                    reverse=True):
        if a.source_name not in index_of:
            continue
        paper = papers[index_of[a.source_name]]
        url = a.url[len(paper["o"]):] if a.url.startswith(paper["o"] + "/") else a.url
        when = a.published_at or a.collected_at
        row = [a.title, index_of[a.source_name], url, int(when.timestamp()) if when else 0]
        if story_of.get(a.url_hash):
            row.append(story_of[a.url_hash])
        rows.append(row)
    settings.editions_dir.mkdir(parents=True, exist_ok=True)
    path = settings.editions_dir / f"{date}.search.json"
    path.write_text(json.dumps({"date": date, "papers": papers, "articles": rows}, ensure_ascii=False,
                               separators=(",", ":")), encoding="utf-8")
    return path


# ----------------------------------------------------------------------------- favicons


def favicon_name(domain: str) -> str:
    return re.sub(r"[^a-z0-9.-]", "_", domain.split("/")[0].lower()) + ".png"


def _to_png(data: bytes) -> bytes | None:
    try:
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        if getattr(img, "n_frames", 1) > 1 or img.format == "ICO":
            sizes = sorted(img.info.get("sizes") or [], reverse=True)
            if sizes:
                img.size = sizes[0]  # pick the largest ICO frame
        img = img.convert("RGBA")
        img.thumbnail((64, 64))
        canvas = img.resize((32, 32))
        buf = io.BytesIO()
        canvas.save(buf, format="PNG", optimize=True)
        return buf.getvalue()
    except Exception:
        return None


async def _fetch_icon(http: Http, home: str) -> bytes | None:
    candidates = []
    try:
        r = await http.get(home, timeout=12)
        soup = BeautifulSoup(r.text[:200_000], "html.parser")
        for link in soup.find_all("link", href=True):
            rel = " ".join(link.get("rel") or []).lower()
            if "apple-touch-icon" in rel:
                candidates.insert(0, urljoin(str(r.url), link["href"]))
            elif "icon" in rel and not link["href"].endswith(".svg"):
                candidates.append(urljoin(str(r.url), link["href"]))
    except FetchError:
        pass
    candidates.append(urljoin(home, "/favicon.ico"))
    for url in dict.fromkeys(candidates):
        try:
            r = await http.get(url, timeout=10, max_bytes=500_000)
        except FetchError:
            continue
        png = await asyncio.to_thread(_to_png, r.content)
        if png:
            return png
    return None


async def ensure_favicons(http: Http, settings: Settings) -> int:
    """Download each source's icon once (32×32 PNG in web/public/favicons). Returns how many are new."""
    settings.favicons_dir.mkdir(parents=True, exist_ok=True)
    missing_file = settings.favicons_dir / "_missing.json"
    try:
        missing = json.loads(missing_file.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        missing = {}
    now = datetime.now(timezone.utc)
    todo = []
    for src in settings.load_sources():
        name = favicon_name(src.domain)
        if (settings.favicons_dir / name).exists():
            continue
        last = missing.get(name)
        if last and now - datetime.fromisoformat(last) < timedelta(days=7):
            continue
        todo.append((name, src.home_url))
    todo = list(dict(todo).items())

    async def one(name: str, home: str) -> bool:
        png = await _fetch_icon(http, home)
        if png:
            (settings.favicons_dir / name).write_bytes(png)
            missing.pop(name, None)
            return True
        missing[name] = now.isoformat()
        return False

    results = await asyncio.gather(*(one(n, h) for n, h in todo))
    missing_file.write_text(json.dumps(missing, indent=1), encoding="utf-8")
    return sum(results)


def available_icons(settings: Settings) -> set[str]:
    if not settings.favicons_dir.exists():
        return set()
    return {p.name for p in settings.favicons_dir.glob("*.png")}
