"""Step 1 · Collect EVERYTHING each paper published in the window.

For every source, all methods run and their results are merged (not "first one wins"):
  1. feeds listed in sources.json
  2. every section feed discovered from the homepage (<link rel=alternate>) and the paper's RSS index
     pages (/rss, /rss.cms, /rssfeeds …) — up to FEEDS_PER_SOURCE, cached for 7 days
  3. news sitemaps from robots.txt (these list every article of the last ~2 days) and, for papers whose
     sitemaps carry no headlines, the page <head> of each new article URL (title only, robots-allowed)
  4. Google News RSS — last resort, and only if news.google.com's robots.txt allows it
No per-paper cap by default. With conditional=True (used by the pipeline) feeds and sitemaps are polled
with If-None-Match / If-Modified-Since, so frequent polling costs publishers almost nothing.
"""
from __future__ import annotations

import asyncio
import gzip
import html as htmllib
import json
import logging
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin, urlsplit

import feedparser
from bs4 import BeautifulSoup
from dateutil import parser as dateparser

from . import gnews, rules
from .config import Settings, Source
from .extract import page_meta
from .models import Article
from .net import FetchError, Http
from .urls import belongs_to, clean_url, host_of, url_hash

log = logging.getLogger("7am.collect")

COMMON_FEED_PATHS = ("/feed", "/feed/", "/rss.xml", "/feeds/rss", "/index.xml")
FEED_INDEX_PATHS = ("/rss", "/rss/", "/rss.cms", "/rssfeeds", "/rssfeeds/", "/rss-feeds", "/rss-feed", "/feeds",
                    "/rss.html")
COMMON_SITEMAP_PATHS = ("/news-sitemap.xml", "/sitemap-news.xml", "/sitemap_news.xml", "/news_sitemap.xml",
                        "/sitemap/news.xml", "/sitemaps/news.xml", "/sitemap.xml", "/sitemap_index.xml")
FEEDLIKE = re.compile(r"(\.xml|\.rss|\.cms|/feeds?/?|/rss/?|/feeder/default\.rss|/atom/?)($|\?)", re.I)
# Arabic/Urdu and the Indic scripts after Devanagari (Bengali … Malayalam): not English, Hindi or Marathi
_OTHER_SCRIPT = re.compile(r"[؀-ۿঀ-ൿ]")


def other_script(title: str) -> bool:
    return bool(_OTHER_SCRIPT.search(title))
_DIGITS = re.compile(r"\d{5,}")
_DATE_PATH = re.compile(r"/\d{4}/\d{2}/\d{2}/")


def looks_like_article(path: str) -> bool:
    """Article URL heuristic for sitemap entries. Deliberately regex-light and linear: a nested-wildcard
    pattern here backtracked catastrophically on long hyphenated slugs (60 ms per Times-of-India URL)."""
    path = path.rstrip("/")
    last = path.rsplit("/", 1)[-1]
    return (last.endswith((".html", ".htm", ".cms", ".ece")) or last.count("-") >= 3
            or bool(_DIGITS.search(path)) or bool(_DATE_PATH.search(path + "/")))
CACHE_TTL = timedelta(days=7)
IST = timezone(timedelta(hours=5, minutes=30))


@dataclass
class SourceResult:
    source: Source
    methods: list[str] = field(default_factory=list)
    items: list[Article] = field(default_factory=list)  # new this pass
    feeds: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    stale: int = 0
    not_modified: int = 0  # feeds/sitemaps that answered "304: nothing new since last time"
    seconds: float = 0.0
    in_window: int | None = None  # all articles stored for this paper in the window (set by the pipeline)

    @property
    def method(self) -> str | None:
        return "+".join(self.methods) if self.methods else None

    @property
    def ok(self) -> bool:
        return (self.in_window if self.in_window is not None else len(self.items)) > 0


# ----------------------------------------------------------------------------- text helpers

_WS = re.compile(r"\s+")
_TAG = re.compile(r"<[^>]*>")
_SCRIPT = re.compile(r"<(script|style|noscript)\b[^>]*>.*?</\1\s*>", re.S | re.I)


def strip_html(value: str) -> str:
    """Plain text from feed HTML. A regex is enough here (and ~50x faster than building a DOM per item)."""
    if not value:
        return ""
    if "<" in value and ">" in value:
        value = _TAG.sub(" ", _SCRIPT.sub(" ", value))
    return _WS.sub(" ", htmllib.unescape(value)).strip()


def make_snippet(text: str, title: str, limit: int = 300) -> str:
    text = text.strip()
    if not text or text.lower() == title.lower():
        return ""
    if len(text) <= limit:
        return text
    cut = text[:limit]
    return (cut.rsplit(" ", 1)[0] if " " in cut[200:] else cut).rstrip(" ,;:-") + "…"


def _sane_date(dt: datetime | None, now: datetime) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=IST)  # Indian feeds that omit a zone are almost always IST
    dt = dt.astimezone(timezone.utc)
    if dt > now + timedelta(minutes=15):
        dt = dt - timedelta(hours=5, minutes=30)  # IST mislabelled as UTC
    return min(dt, now)  # a story can't be published in the future (some sites' clocks run ahead)


def _entry_date(entry, now: datetime) -> datetime | None:
    for key in ("published_parsed", "updated_parsed", "created_parsed"):
        st = entry.get(key)
        if st:
            try:
                return _sane_date(datetime(*st[:6], tzinfo=timezone.utc), now)
            except (TypeError, ValueError):
                pass
    for key in ("published", "updated", "pubdate", "dc_date"):
        raw = entry.get(key)
        if raw:
            try:
                return _sane_date(dateparser.parse(raw), now)
            except (ValueError, OverflowError, TypeError):
                pass
    return None


def _parse_date(raw: str | None, now: datetime) -> datetime | None:
    """Sitemap dates are almost always ISO 8601: the stdlib parser is ~50x faster than dateutil,
    which matters when a sitemap index lists hundreds of thousands of URLs."""
    if not raw:
        return None
    raw = raw.strip()
    try:
        return _sane_date(datetime.fromisoformat(raw.replace("Z", "+00:00")), now)
    except ValueError:
        pass
    try:
        return _sane_date(dateparser.parse(raw), now)
    except (ValueError, OverflowError, TypeError):
        return None


def _looks_like_feed(content: bytes, ctype: str) -> bool:
    head = content[:2000].lstrip().lower()
    return b"<rss" in head or b"<feed" in head or b"<rdf" in head or (
        ("xml" in ctype or "rss" in ctype) and b"<html" not in head and b"<urlset" not in head
        and b"<sitemapindex" not in head)


def _article(src: Source, *, url: str, title: str, snippet: str = "", categories=None,
             published: datetime | None, now: datetime, method: str, feed_text: str = "") -> Article | None:
    title = _WS.sub(" ", htmllib.unescape(title or "")).strip()
    if not url or len(title) < 8 or _OTHER_SCRIPT.search(title):
        return None  # e.g. a Hindi group's Telugu sister site leaking in through a shared sitemap
    url = clean_url(url)
    if not url.startswith("http") or rules.is_junk(url, title):
        return None
    return Article(
        url=url, url_hash=url_hash(url), source_id=src.id, source_name=src.name, domain=src.host,
        lang=src.lang, kind=src.kind, title=title, snippet=make_snippet(snippet, title),
        categories=[c for c in (categories or []) if c][:8], published_at=published, collected_at=now,
        method=method, feed_text=feed_text,
    )


def parse_feed_bytes(content: bytes, src: Source, method: str, now: datetime,
                     base_url: str = "") -> list[Article]:
    # we strip all HTML ourselves and never render feed markup, so skip feedparser's costly sanitiser
    parsed = feedparser.parse(content, sanitize_html=False, resolve_relative_uris=False)
    out: list[Article] = []
    for e in parsed.entries:
        link = e.get("link") or (e.get("id") if str(e.get("id", "")).startswith("http") else "")
        if base_url and link and not link.startswith("http"):
            link = urljoin(base_url, link)
        title = strip_html(e.get("title", ""))
        summary_html = e.get("summary", "") or e.get("description", "")
        content_html = ""
        if e.get("content"):
            content_html = max((c.get("value", "") for c in e["content"]), key=len, default="")
        summary = strip_html(summary_html)
        full = strip_html(content_html) if content_html else ""
        cats = [t.get("term", "") for t in e.get("tags", []) if isinstance(t, dict)]
        if method == "google_news":
            publisher = (e.get("source") or {}).get("title")
            publisher_url = (e.get("source") or {}).get("href", "")
            if publisher_url and not belongs_to(publisher_url, src.domain.split("/")[0]):
                continue
            title = gnews.strip_publisher_suffix(title, publisher)
            link = gnews.decode_article_url(link) or link
            summary = ""  # Google's description is just the headline + publisher again
        art = _article(src, url=link, title=title, snippet=summary or full, categories=cats,
                       published=_entry_date(e, now), now=now, method=method,
                       feed_text=full if len(full.split()) >= 60 else "")
        if art:
            out.append(art)
    return out


def _within(articles: list[Article], now: datetime, hours: int) -> tuple[list[Article], int]:
    cutoff = now - timedelta(hours=hours)
    fresh = [a for a in articles if a.published_at is None or a.published_at >= cutoff]
    return fresh, len(articles) - len(fresh)


def _fresh_ts(ts: str | None) -> bool:
    try:
        return bool(ts) and datetime.now(timezone.utc) - datetime.fromisoformat(ts) < CACHE_TTL
    except ValueError:
        return False


# ----------------------------------------------------------------------------- collector


class Collector:
    def __init__(self, http: Http, settings: Settings, cache: dict | None = None, *,
                 known: set[str] | None = None, conditional: bool = False, sources: list[Source] | None = None):
        self.http = http
        self.s = settings
        self.cache = cache if cache is not None else {}
        self.known = known or set()  # url hashes already stored: never re-read their pages
        self.conditional = conditional
        self.now = datetime.now(timezone.utc)
        self.moved: set[str] = set()  # sources whose homepage redirects to another site
        self.memo: dict[str, list[Article]] = {}  # feeds already fetched during discovery this pass
        two_days_ago = time.time() - 2 * 86400
        self.checked: dict[str, float] = {h: t for h, t in (self.cache.get("_checked") or {}).items()
                                          if t > two_days_ago}  # article pages already head-read
        self.hosts = {s.host.removeprefix("www."): s.id for s in (sources or [])}
        self.done = 0
        self.total = sum(1 for s in (sources or []) if s.enabled)

    # ------------------------------------------------------------------ helpers
    def _foreign(self, url: str, src: Source) -> bool:
        """True if url lives on another paper's own host (e.g. agrowon.esakal.com when reading Sakal)."""
        owner = self._owner(host_of(url))
        return owner is not None and owner != src.id

    def _owner(self, host: str) -> str | None:
        cache = self.__dict__.setdefault("_owner_cache", {})
        if host not in cache:
            best = None
            for h, sid in self.hosts.items():
                if (host == h or host.endswith("." + h)) and (best is None or len(h) > len(best[0])):
                    best = (h, sid)
            cache[host] = best[1] if best else None
        return cache[host]

    def _own(self, url: str, src: Source) -> bool:
        return belongs_to(url, src.host) and not self._foreign(url, src)

    async def _fetch_feed(self, url: str, src: Source, method: str, res: SourceResult, *,
                          conditional: bool, report: bool) -> list[Article] | None:
        """Parsed items ([] = unchanged since last poll), or None if url isn't a usable feed."""
        try:
            r = await self.http.get(url, conditional=conditional)
        except FetchError as e:
            if report:
                res.errors.append(f"{method} {_short(url)}: {e.reason}")
            return None
        if r.status_code == 304:
            res.not_modified += 1
            return []
        if not _looks_like_feed(r.content, r.headers.get("content-type", "")):
            return None
        items = parse_feed_bytes(r.content, src, method, self.now, str(r.url))
        if method == "discovered":
            items = [a for a in items if not self._foreign(a.url, src)]
        return items or None

    # ------------------------------------------------------------------ feed discovery (weekly)
    async def _expand_index(self, url: str, src: Source) -> list[str]:
        """An RSS index page → every feed it links to (or [url] if it is itself a feed)."""
        try:
            r = await self.http.get(url)
        except FetchError:
            return []
        if _looks_like_feed(r.content, r.headers.get("content-type", "")):
            self.memo.setdefault(url, parse_feed_bytes(r.content, src, "discovered", self.now, str(r.url)))
            return [url]
        if "html" not in r.headers.get("content-type", "html"):
            return []
        soup = BeautifulSoup(r.text, "html.parser")
        links = []
        for a in soup.find_all("a", href=True):
            href = urljoin(str(r.url), a["href"].strip())
            if FEEDLIKE.search(urlsplit(href).path + ("?" if urlsplit(href).query else "")) and self._own(href, src):
                links.append(href)
        return list(dict.fromkeys(links))[:200]

    async def discover_feeds(self, src: Source, res: SourceResult) -> list[str]:
        entry = self.cache.get(src.id) or {}
        if _fresh_ts(entry.get("feeds_ts")):
            if entry.get("moved"):
                self.moved.add(src.id)
                res.errors.append("homepage redirects to another site — site moved or discontinued")
            return list(entry.get("feeds", []))

        home = src.home_url
        parts = urlsplit(home)
        base = home.rstrip("/") if parts.path.strip("/") else f"{parts.scheme}://{parts.netloc}"
        alternates: list[str] = []
        index_pages: list[str] = []
        try:
            r = await self.http.get(home)
            final = str(r.url)
            if not belongs_to(final, src.host):
                res.errors.append(f"homepage redirects to {urlsplit(final).netloc} — site moved or discontinued? "
                                  f"update 'domain' in sources.json")
                self.moved.add(src.id)
                self.cache[src.id] = {**entry, "feeds": [], "feeds_ts": self.now.isoformat(), "moved": True}
                return []
            fparts = urlsplit(final)
            if fparts.netloc != parts.netloc and not parts.path.strip("/"):
                base = f"{fparts.scheme}://{fparts.netloc}"
            soup = BeautifulSoup(r.text, "html.parser")
            for link in soup.find_all("link", href=True):
                rel = " ".join(link.get("rel") or []).lower()
                ctype = (link.get("type") or "").lower()
                if "alternate" in rel and ("rss" in ctype or "atom" in ctype or ctype.endswith("xml")):
                    alternates.append(urljoin(final, link["href"]))
            for a in soup.find_all("a", href=True):
                href = urljoin(final, a["href"].strip())
                if re.search(r"(^|[/._-])(rss|feeds?)([/._-]|$)", urlsplit(href).path, re.I) and self._own(href, src):
                    index_pages.append(href)
        except FetchError as e:
            res.errors.append(f"homepage: {e.reason}")

        targets = list(dict.fromkeys(alternates + [base + p for p in COMMON_FEED_PATHS] + index_pages[:10]
                                     + [base + p for p in FEED_INDEX_PATHS]))
        expanded = await asyncio.gather(*(self._expand_index(u, src) for u in targets))
        listed = set(src.feeds)
        candidates = [u for u in dict.fromkeys(x for xs in expanded for x in xs)
                      if u not in listed and "comments" not in u.lower()][: self.s.feeds_per_source * 2]
        need = [u for u in candidates if u not in self.memo]
        fetched = await asyncio.gather(*(self._fetch_feed(u, src, "discovered", res, conditional=False, report=False)
                                         for u in need))
        for u, items in zip(need, fetched):
            if items:
                self.memo[u] = items
        good = [u for u in candidates if self.memo.get(u)][: self.s.feeds_per_source]
        self.cache[src.id] = {**entry, "feeds": good, "feeds_ts": self.now.isoformat(), "moved": False}
        return good

    # ------------------------------------------------------------------ sitemaps
    async def _sitemap(self, url: str, src: Source, res: SourceResult, depth: int
                       ) -> tuple[list[Article], list[tuple[str, datetime | None]], bool]:
        """→ (articles with headlines, plain (url, lastmod) entries, worked?)"""
        try:
            # top-level files are always read in full: an unchanged index can still point at changed children
            r = await self.http.get(url, timeout=25, conditional=self.conditional and depth > 0)
        except FetchError as e:
            if "404" not in e.reason and "410" not in e.reason:
                res.errors.append(f"sitemap {_short(url)}: {e.reason}")
            return [], [], False
        if r.status_code == 304:
            res.not_modified += 1
            return [], [], True
        content = r.content
        if content[:2] == b"\x1f\x8b":
            try:
                content = gzip.decompress(content)
            except OSError:
                return [], [], False
        try:
            root = ET.fromstring(content)
        except ET.ParseError:
            return [], [], False
        tag = _local(root.tag)
        if tag == "sitemapindex" and depth == 0:
            today = self.now.astimezone(IST)
            tokens = {d.strftime(f) for d in (today, today - timedelta(days=1))
                      for f in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%Y-%m", "%Y/%m", "%d-%m-%Y")}
            recent = self.now - timedelta(days=2)
            children = []
            for sm in root:
                loc = _child_text(sm, "loc")
                if not loc or not self._own(loc, src):
                    continue
                lastmod = _parse_date(_child_text(sm, "lastmod"), self.now)
                is_news = "news" in loc.lower()
                dated = any(t in loc for t in tokens)
                if is_news or dated or (lastmod and lastmod >= recent):
                    children.append((not is_news, not dated, -(lastmod.timestamp() if lastmod else 0), loc))
            children.sort()
            results = await asyncio.gather(*(self._sitemap(c[3], src, res, 1) for c in children[:8]))
            titled = [a for t, _, _ in results for a in t]
            plain = [p for _, ps, _ in results for p in ps]
            return titled, plain, any(ok for _, _, ok in results)
        if tag != "urlset":
            return [], [], False
        titled: list[Article] = []
        plain: list[tuple[str, datetime | None]] = []
        for u in root:
            loc = _child_text(u, "loc")
            if not loc or not belongs_to(loc, src.domain) or self._foreign(loc, src):
                continue
            news = next((c for c in u if _local(c.tag) == "news"), None)
            title, pub, lang = "", None, None
            if news is not None:
                title = _deep_text(news, "title") or ""
                pub = _deep_text(news, "publication_date")
                lang = _deep_text(news, "language")
            published = _parse_date(pub or _child_text(u, "lastmod"), self.now)
            if not title:
                plain.append((loc, published))
                continue
            if lang and lang[:2].lower() in ("en", "hi", "mr") and lang[:2].lower() != src.lang:
                continue
            art = _article(src, url=loc, title=title, published=published, now=self.now, method="sitemap")
            if art:
                titled.append(art)
        return titled, plain, True

    async def sitemap_articles(self, src: Source, res: SourceResult, have: set[str]) -> list[Article]:
        if src.id in self.moved:
            return []
        entry = self.cache.get(src.id) or {}
        home = src.home_url
        parts = urlsplit(home)
        origin = f"{parts.scheme}://{parts.netloc}"
        if _fresh_ts(entry.get("sitemaps_ts")) and entry.get("sitemaps"):
            candidates = list(entry["sitemaps"])
        else:
            robots = await self.http.get_robots(home)
            listed = [u for u in robots.sitemaps if belongs_to(u, src.host)]
            listed.sort(key=lambda u: ("news" not in u.lower(), "index" in u.lower(), len(u)))
            candidates = list(dict.fromkeys(listed[:10] + [origin + p for p in COMMON_SITEMAP_PATHS]))

        titled: list[Article] = []
        plain: list[tuple[str, datetime | None]] = []
        worked: list[str] = []
        for url in candidates[:14]:
            # once a headline-carrying news sitemap is found, the generic /sitemap.xml fallbacks add nothing
            if titled and url.endswith(("/sitemap.xml", "/sitemap_index.xml")) and url not in entry.get("sitemaps", []):
                break
            t, p, ok = await self._sitemap(url, src, res, 0)
            if ok:
                worked.append(url)
            titled.extend(t)
            plain.extend(p)
        self.cache[src.id] = {**(self.cache.get(src.id) or {}), "sitemaps": worked,
                              "sitemaps_ts": self.now.isoformat() if worked else None}
        if plain:
            seen = have | {a.url_hash for a in titled}
            titled.extend(await self._plain_articles(plain, src, seen))
        return titled

    async def _plain_articles(self, entries: list[tuple[str, datetime | None]], src: Source,
                              seen: set[str]) -> list[Article]:
        """Sitemap URLs without headlines: read just the page <head> of each NEW article for its title."""
        cutoff = self.now - timedelta(hours=self.s.hours_window)
        today = self.now.astimezone(IST)
        tokens = {d.strftime(f) for d in (today, today - timedelta(days=1)) for f in ("%Y/%m/%d", "%Y-%m-%d")}
        fresh: dict[str, tuple[str, datetime | None]] = {}
        for loc, lastmod in entries:
            if not looks_like_article(urlsplit(loc).path) or rules.is_junk(loc, ""):
                continue
            if not ((lastmod and lastmod >= cutoff) or (lastmod is None and any(t in loc for t in tokens))):
                continue
            h = url_hash(clean_url(loc))
            if h in seen or h in self.known or h in fresh or h in self.checked:
                continue
            fresh[h] = (loc, lastmod)
        todo = sorted(fresh.values(), key=lambda x: x[1] or self.now, reverse=True)
        if self.s.plain_sitemap_pages > 0:
            todo = todo[: self.s.plain_sitemap_pages]

        async def one(loc: str, lastmod: datetime | None) -> Article | None:
            self.checked[url_hash(clean_url(loc))] = time.time()  # read each page at most once
            try:
                r = await self.http.get(loc, head_only=True)
            except FetchError:
                return None
            if "html" not in r.headers.get("content-type", "html"):
                return None
            meta = await asyncio.to_thread(page_meta, r.text)
            published = _sane_date(meta["published"], self.now) if meta["published"] else lastmod
            return _article(src, url=loc, title=meta["title"], snippet=meta["description"],
                            published=published, now=self.now, method="sitemap")

        results = await asyncio.gather(*(one(loc, lm) for loc, lm in todo))
        return [a for a in results if a]

    # ------------------------------------------------------------------ google news (robots-gated)
    async def google_news(self, src: Source, res: SourceResult) -> list[Article]:
        if not self.s.google_news_fallback:
            return []
        return await self._fetch_feed(gnews.gnews_url(src), src, "google_news", res,
                                      conditional=False, report=True) or []

    # ------------------------------------------------------------------ one paper
    async def collect_source(self, src: Source) -> SourceResult:
        res = SourceResult(source=src)
        t0 = time.monotonic()
        found: dict[str, Article] = {}

        def add(items: list[Article], method: str, feed: str | None = None) -> None:
            fresh, stale = _within(items, self.now, self.s.hours_window)
            res.stale += stale
            for a in fresh:
                found.setdefault(a.url_hash, a)
            if fresh:
                if method not in res.methods:
                    res.methods.append(method)
                if feed:
                    res.feeds.append(feed)

        try:
            listed = list(dict.fromkeys(src.feeds))
            discovered = await self.discover_feeds(src, res)
            feeds = listed + [u for u in discovered if u not in listed]

            async def poll(u: str) -> tuple[str, list[Article] | None]:
                if u in self.memo:  # just fetched while discovering
                    return u, self.memo[u]
                method = "rss" if u in listed else "discovered"
                return u, await self._fetch_feed(u, src, method, res, conditional=self.conditional,
                                                 report=u in listed)

            for u, items in await asyncio.gather(*(poll(u) for u in feeds)):
                if items:
                    add(items, "rss" if u in listed else "discovered", u)

            add(await self.sitemap_articles(src, res, set(found) | self.known), "sitemap")

            if not found and not res.not_modified:
                add(await self.google_news(src, res), "google_news")
        except Exception as e:  # never let one source crash the run
            log.exception("source %s crashed", src.name)
            res.errors.append(f"crash: {type(e).__name__}: {e}")

        items = sorted(found.values(), key=lambda a: a.published_at or self.now, reverse=True)
        uniq, seen_titles = [], set()
        for a in items:  # same headline under two URLs is one article
            key = " ".join(a.title.lower().split())
            if key not in seen_titles:
                seen_titles.add(key)
                uniq.append(a)
        if self.s.max_items_per_source > 0:
            uniq = uniq[: self.s.max_items_per_source]
        res.items = uniq
        res.seconds = time.monotonic() - t0
        self.done += 1
        log.info("[%d/%d] %-24s %4d new  (%s)  %.0fs", self.done, self.total, src.name, len(uniq),
                 res.method or ("unchanged" if res.not_modified else "nothing"), res.seconds)
        return res


def _short(url: str) -> str:
    p = urlsplit(url)
    return (p.netloc + p.path)[:70]


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _child_text(el, name: str) -> str | None:
    for c in el:
        if _local(c.tag) == name:
            return (c.text or "").strip()
    return None


def _deep_text(el, name: str) -> str | None:
    for c in el.iter():
        if _local(c.tag) == name:
            return (c.text or "").strip()
    return None


def load_feed_cache(settings: Settings) -> dict:
    try:
        return json.loads(settings.feed_cache_path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_feed_cache(settings: Settings, cache: dict) -> None:
    settings.feed_cache_path.parent.mkdir(parents=True, exist_ok=True)
    settings.feed_cache_path.write_text(json.dumps(cache, indent=1, ensure_ascii=False), encoding="utf-8")


async def collect_all(settings: Settings, sources: list[Source], http: Http | None = None, *,
                      known: set[str] | None = None, conditional: bool = False) -> list[SourceResult]:
    cache = load_feed_cache(settings)
    own = http is None
    http = http or Http(settings)
    if conditional:
        week_ago = time.time() - 7 * 86400
        http.validators.update({u: v for u, v in (cache.get("_http") or {}).items() if v.get("ts", 0) > week_ago})
    try:
        collector = Collector(http, settings, cache, known=known, conditional=conditional,
                              sources=settings.load_sources())
        collector.total = sum(1 for s in sources if s.enabled)
        results = await asyncio.gather(*(collector.collect_source(s) for s in sources if s.enabled))
    finally:
        if own:
            await http.client.aclose()
    if conditional:
        cache["_http"] = http.validators
    cache["_checked"] = collector.checked
    save_feed_cache(settings, cache)
    # cross-source dedupe by URL hash (syndicated copies)
    seen: set[str] = set()
    for res in results:
        kept = []
        for a in res.items:
            if a.url_hash not in seen:
                seen.add(a.url_hash)
                kept.append(a)
        res.items = kept
    return list(results)
