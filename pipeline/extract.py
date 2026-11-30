"""Step 2 · Extract article text (in memory only — never persisted).

trafilatura is used when its lxml dependency can load; otherwise a BeautifulSoup fallback.
Blocked / paywalled pages fall back to the RSS title + snippet. No paywall bypassing.
"""
from __future__ import annotations

import asyncio
import html as htmllib
import logging
import re
import threading
from datetime import datetime

from bs4 import BeautifulSoup
from dateutil import parser as dateparser

from .models import Article
from .net import FetchError, Http

log = logging.getLogger("7am.extract")

try:  # lxml can be blocked by OS application-control policies; degrade gracefully
    import trafilatura  # type: ignore

    HAVE_TRAFILATURA = True
except Exception:  # pragma: no cover - environment dependent
    trafilatura = None
    HAVE_TRAFILATURA = False

_LXML_LOCK = threading.Lock()
_WS = re.compile(r"\s+")
BOILERPLATE = re.compile(
    r"^(also read|read more|read also|click here|follow us|subscribe|download the app|advertisement|"
    r"ये भी पढ़ें|यह भी पढ़ें|हे पण वाचा|हेही वाचा|अधिक वाचा|पढ़ें:|watch:|photo:|image:|file photo|"
    r"representational image|(updated|published|first published)\s*:)|"
    r"(e-paper|epaper|newsletter|google news|whatsapp channel|sign up for|get the app|download our app|"
    r"experience a more refined|for more (news|updates)|all rights reserved|"
    r"\b(updated|published|last updated|first published)\s*:|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}|"
    r"^by\s+[^|]{2,40}\|)",
    re.I,
)


def _fallback_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "header", "footer", "aside", "form", "figure",
                     "iframe", "svg", "button"]):
        tag.decompose()
    container = soup.find("article") or soup.find(attrs={"itemprop": "articleBody"})
    if container is None:
        best, best_len = None, 0
        for div in soup.find_all(["div", "section", "main"]):
            plen = sum(len(p.get_text(" ", strip=True)) for p in div.find_all("p", recursive=False))
            if plen > best_len:
                best, best_len = div, plen
        container = best or soup
    paras = []
    for p in container.find_all("p"):
        t = _WS.sub(" ", p.get_text(" ", strip=True))
        if len(t) >= 40 and not BOILERPLATE.search(t):
            paras.append(t)
    return "\n".join(paras)


def text_from_html(html: str, url: str = "") -> str:
    text = ""
    if HAVE_TRAFILATURA:
        try:
            # one extraction at a time: lxml segfaulted when trafilatura ran in several threads at once
            with _LXML_LOCK:
                text = trafilatura.extract(html, url=url or None, include_comments=False, include_tables=False,
                                           favor_precision=True, deduplicate=True) or ""
        except Exception as e:  # trafilatura can choke on odd markup
            log.debug("trafilatura failed on %s: %s", url, e)
    if len(text.split()) < 40:
        alt = _fallback_text(html)
        if len(alt.split()) > len(text.split()):
            text = alt
    lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not BOILERPLATE.search(ln.strip())]
    return "\n".join(lines)


_META_TAG = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


def _metas(html: str) -> dict[str, str]:
    """All <meta name|property|itemprop=… content=…> in the page head (regex: ~50x faster than a DOM,
    which matters when reading thousands of article heads per collection pass)."""
    end = html.lower().find("</head>")
    head = html[: end if end != -1 else 300_000]
    out: dict[str, str] = {}
    for tag in _META_TAG.finditer(head):
        attrs = {k.lower(): (a or b or c) for k, a, b, c in _ATTR.findall(tag.group(0))}
        key = (attrs.get("property") or attrs.get("name") or attrs.get("itemprop") or "").lower()
        if key and attrs.get("content") and key not in out:
            out[key] = _WS.sub(" ", htmllib.unescape(attrs["content"])).strip()
    return out


def clean_page_title(title: str) -> str:
    for sep in (" | ", " - ", " – ", " — ", " :: "):
        if sep in title:
            head, _, tail = title.rpartition(sep)
            if len(tail) <= 32 and len(head) >= 12:
                title = head
    return title.strip()


def page_meta(html: str) -> dict:
    metas = _metas(html)

    def first(*names: str) -> str:
        return next((metas[n] for n in names if metas.get(n)), "")

    title = first("og:title", "twitter:title")
    if not title:
        m = _TITLE.search(html[:300_000])
        title = _WS.sub(" ", htmllib.unescape(re.sub(r"<[^>]+>", " ", m.group(1)))).strip() if m else ""
    raw = first("article:published_time", "publish-date", "pubdate", "datepublished", "og:updated_time")
    if not raw:
        m = re.search(r'"datePublished"\s*:\s*"([^"]+)"', html)
        raw = m.group(1) if m else ""
    published = None
    if raw:
        try:
            published = datetime.fromisoformat(raw.strip().replace("Z", "+00:00"))
        except ValueError:
            try:
                published = dateparser.parse(raw)
            except (ValueError, OverflowError, TypeError):
                published = None
    return {
        "title": clean_page_title(title),
        "description": first("og:description", "description", "twitter:description"),
        "published": published,
    }


async def fetch_text(http: Http, article: Article) -> str:
    """Fetch the article page and return extracted text ('' if blocked/unavailable)."""
    if "news.google.com" in article.url:
        return ""
    try:
        r = await http.get(article.url, timeout=15)
    except FetchError as e:
        log.debug("extract skip %s: %s", article.url, e.reason)
        return ""
    ctype = r.headers.get("content-type", "")
    if "html" not in ctype and "xml" not in ctype:
        return ""
    return await asyncio.to_thread(text_from_html, r.text, article.url)


async def extract_articles(http: Http, articles: list[Article]) -> int:
    """Fill `article.text` in place. Returns how many got usable text."""

    async def one(a: Article) -> bool:
        if a.text:
            return True
        if a.feed_text and len(a.feed_text.split()) >= 120:
            a.text = a.feed_text
            return True
        a.text = await fetch_text(http, a)
        return len(a.text.split()) >= 40

    results = await asyncio.gather(*(one(a) for a in articles), return_exceptions=True)
    return sum(1 for r in results if r is True)
