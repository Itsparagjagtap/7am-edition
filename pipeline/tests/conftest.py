from __future__ import annotations

import json
import sys
from email.utils import format_datetime
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.config import load_settings  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"

TEST_SOURCES = [
    {"name": "Test Times", "domain": "testtimes.example", "lang": "en", "kind": "print", "region": "National",
     "feeds": ["https://testtimes.example/rss.xml"], "enabled": True},
    {"name": "Daily Test Herald", "domain": "herald.example", "lang": "en", "kind": "print", "region": "National",
     "feeds": ["https://herald.example/feed/"], "enabled": True},
    {"name": "Test Samachar", "domain": "samachar.example", "lang": "hi", "kind": "print", "region": "National",
     "feeds": ["https://samachar.example/rss"], "enabled": True},
    {"name": "Test Batmya", "domain": "batmya.example", "lang": "mr", "kind": "print", "region": "Maharashtra",
     "feeds": [], "enabled": True},  # no listed feed → must be auto-discovered from the homepage
    {"name": "Blocked Daily", "domain": "blocked.example", "lang": "en", "kind": "print", "region": "National",
     "feeds": ["https://blocked.example/rss"], "enabled": True},  # 403 everywhere → reported as failed
    {"name": "Sitemap Daily", "domain": "sitemapdaily.example", "lang": "en", "kind": "print", "region": "Pune",
     "feeds": [], "enabled": True},  # no feed at all: plain sitemap + page <head> titles
]


def iso(hours_ago: float) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat(timespec="seconds")


def herald_news_sitemap() -> str:
    """Google-News-style sitemap: lists a story the RSS feed does NOT carry (must still be collected)."""
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9">
 <url><loc>https://herald.example/business/rbi-holds-repo-rate</loc>
  <news:news><news:publication><news:name>Herald</news:name><news:language>en</news:language></news:publication>
  <news:publication_date>{iso(1)}</news:publication_date>
  <news:title>RBI keeps repo rate unchanged at 6.5 per cent, raises growth forecast</news:title></news:news></url>
 <url><loc>https://herald.example/india/parliament-passes-delimitation-bill</loc>
  <news:news><news:publication><news:name>Herald</news:name><news:language>en</news:language></news:publication>
  <news:publication_date>{iso(3)}</news:publication_date>
  <news:title>Parliament passes the delimitation bill with a two-thirds majority</news:title></news:news></url>
</urlset>"""


def plain_sitemap() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
 <url><loc>https://sitemapdaily.example/city/new-metro-line-opens-in-pune-today</loc><lastmod>{iso(2)}</lastmod></url>
 <url><loc>https://sitemapdaily.example/city/old-flyover-story-from-last-week</loc><lastmod>{iso(80)}</lastmod></url>
 <url><loc>https://sitemapdaily.example/about-us</loc><lastmod>{iso(1)}</lastmod></url>
</urlset>"""


PAGE_HEAD_FETCHES: list[str] = []


def rfc822(hours_ago: float) -> str:
    return format_datetime(datetime.now(timezone.utc) - timedelta(hours=hours_ago))


def render(template: str, **extra) -> str:
    text = (FIXTURES / template).read_text(encoding="utf-8")
    for h in range(0, 49):
        text = text.replace(f"{{AGO_{h}}}", rfc822(h + 0.5))
    for k, v in extra.items():
        text = text.replace("{" + k + "}", v)
    return text


def article_html(title: str, paragraphs: list[str]) -> str:
    body = "".join(f"<p>{p}</p>" for p in paragraphs)
    return (f"<html><head><title>{title} | Test</title><meta property='og:title' content='{title}'></head>"
            f"<body><nav>Home | World</nav><article><h1>{title}</h1>{body}</article><footer>© Test</footer></body></html>")


RBI_PARAS = [
    "The Reserve Bank of India kept the repo rate unchanged at 6.5 per cent on Friday, its monetary policy "
    "committee said after a three-day meeting in Mumbai.",
    "Governor Sanjay Malhotra said inflation is cooling but food prices remain a risk, so the central bank will "
    "stay watchful before cutting rates.",
    "The committee also raised its growth forecast for the year to 7.2 per cent, citing strong investment and "
    "steady rural demand across most states.",
    "Economists had widely expected the pause. Bond yields barely moved and the rupee closed flat against the "
    "dollar after the announcement.",
]
TIGER_PARAS = [
    "A new tiger reserve has been notified in Maharashtra, taking the state's total to seven, the forest "
    "department said on Thursday.",
    "Officials said the reserve will protect a key wildlife corridor between Vidarbha forests and help reduce "
    "conflict with villages nearby.",
    "Conservation groups welcomed the decision and asked for more forest guards and funding for relocation of "
    "families living inside the core area.",
]


def mock_handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    host = request.url.host
    path = request.url.path
    if host == "blocked.example":
        return httpx.Response(403, text="Forbidden")
    if path == "/robots.txt":
        extra = {"herald.example": "Sitemap: https://herald.example/news-sitemap.xml\n",
                 "sitemapdaily.example": "Sitemap: https://sitemapdaily.example/sitemap.xml\n"
                 }.get(host.removeprefix("www."), "")
        return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n" + extra)
    if url == "https://herald.example/news-sitemap.xml":
        return httpx.Response(200, text=herald_news_sitemap(), headers={"content-type": "application/xml"})
    if url == "https://sitemapdaily.example/sitemap.xml":
        return httpx.Response(200, text=plain_sitemap(), headers={"content-type": "application/xml"})
    if url == "https://sitemapdaily.example/city/new-metro-line-opens-in-pune-today":
        PAGE_HEAD_FETCHES.append(url)
        return httpx.Response(200, headers={"content-type": "text/html; charset=utf-8"}, text=(
            "<html><head><title>x</title><meta property='og:title' content='New metro line opens in Pune today'>"
            f"<meta property='article:published_time' content='{iso(2)}'>"
            "<meta property='og:description' content='The 12-km line links Hinjewadi and Shivajinagar.'></head>"
            "<body>" + "<p>filler</p>" * 2000 + "</body></html>"))
    if url == "https://testtimes.example/rss.xml":
        return httpx.Response(200, text=render("rss_testtimes.xml"), headers={"content-type": "application/rss+xml"})
    if url == "https://herald.example/feed/":
        return httpx.Response(200, text=render("rss_herald.xml"), headers={"content-type": "application/rss+xml"})
    if url == "https://samachar.example/rss":
        return httpx.Response(200, text=render("rss_samachar.xml"), headers={"content-type": "application/rss+xml"})
    if url in ("https://www.batmya.example/", "https://batmya.example/"):
        return httpx.Response(200, text=(FIXTURES / "home_batmya.html").read_text(encoding="utf-8"),
                              headers={"content-type": "text/html"})
    if url == "https://www.batmya.example/marathi-rss.xml":
        return httpx.Response(200, text=render("rss_batmya.xml"), headers={"content-type": "application/xml"})
    if "/business/rbi-" in path:
        return httpx.Response(200, text=article_html("RBI keeps repo rate unchanged", RBI_PARAS),
                              headers={"content-type": "text/html; charset=utf-8"})
    if "/tiger-reserve" in path:
        return httpx.Response(200, text=article_html("New tiger reserve in Maharashtra", TIGER_PARAS),
                              headers={"content-type": "text/html; charset=utf-8"})
    return httpx.Response(404, text="not found")


@pytest.fixture
def settings(tmp_path):
    src = tmp_path / "sources.json"
    src.write_text(json.dumps(TEST_SOURCES), encoding="utf-8")
    return load_settings(
        llm_provider="none", data_dir=tmp_path / "data", editions_dir=tmp_path / "editions",
        favicons_dir=tmp_path / "favicons", sources_file=src, report_file=tmp_path / "source_report.csv",
        embedder="tfidf", llm_requests_per_min=6000, http_retries=0, max_stories=50,
    )


@pytest.fixture
def transport():
    return httpx.MockTransport(mock_handler)
