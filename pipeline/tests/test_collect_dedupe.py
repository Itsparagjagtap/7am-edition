import asyncio
from datetime import datetime, timezone

from pipeline.collect import collect_all, parse_feed_bytes
from pipeline.config import Source
from pipeline.gnews import decode_article_url, strip_publisher_suffix
from pipeline.net import Http
from pipeline.rules import is_junk

from .conftest import render


def _src(**kw):
    base = dict(name="Test Times", domain="testtimes.example", lang="en", kind="print", feeds=[])
    base.update(kw)
    return Source(**base)


def test_parse_feed_cleans_and_filters_junk():
    now = datetime.now(timezone.utc)
    items = parse_feed_bytes(render("rss_testtimes.xml").encode(), _src(), "rss", now)
    titles = [a.title for a in items]
    assert not any("Horoscope" in t for t in titles), "junk must be dropped"
    rbi = [a for a in items if a.title.startswith("RBI")]
    assert rbi and all("utm_" not in a.url and "#" not in a.url for a in rbi)
    assert rbi[0].snippet.startswith("The Reserve Bank")  # HTML stripped
    assert rbi[0].categories == ["Business"]
    assert all(len(a.snippet) <= 301 for a in items)


def test_collect_dedupes_window_cap_and_reports_failures(settings, transport):
    async def go():
        async with Http(settings, transport=transport) as http:
            return await collect_all(settings, settings.load_sources(), http)

    results = {r.source.name: r for r in asyncio.run(go())}
    tt = results["Test Times"]
    assert tt.method == "rss"
    urls = [a.url for a in tt.items]
    assert len(urls) == len(set(urls)), "same story with different tracking params is one item"
    assert sum("rbi-repo-rate-unchanged" in u for u in urls) == 1
    assert not any("old-bridge" in u for u in urls), "items older than 24h are skipped"
    assert tt.stale >= 1
    # discovered via <link rel=alternate> on the homepage
    assert results["Test Batmya"].method == "discovered"
    assert len(results["Test Batmya"].items) == 3
    # 403 everywhere: reported, not raised
    blocked = results["Blocked Daily"]
    assert not blocked.ok and blocked.errors


def test_all_methods_are_merged_not_first_wins(settings, transport):
    """RSS working must not stop us reading the news sitemap: it lists stories the feed doesn't."""
    async def go():
        async with Http(settings, transport=transport) as http:
            return await collect_all(settings, settings.load_sources(), http)

    results = {r.source.name: r for r in asyncio.run(go())}
    herald = results["Daily Test Herald"]
    assert herald.methods == ["rss", "sitemap"]
    urls = [a.url for a in herald.items]
    assert any("parliament-passes-delimitation-bill" in u for u in urls), "sitemap-only story collected"
    assert sum("rbi-holds-repo-rate" in u for u in urls) == 1, "in both feed and sitemap → stored once"


def test_plain_sitemap_reads_only_new_page_heads(settings, transport):
    from . import conftest

    conftest.PAGE_HEAD_FETCHES.clear()

    async def go(known=None):
        async with Http(settings, transport=transport) as http:
            return await collect_all(settings, settings.load_sources(), http, known=known, conditional=True)

    first = {r.source.name: r for r in asyncio.run(go())}
    daily = first["Sitemap Daily"]
    assert daily.methods == ["sitemap"]
    assert [a.title for a in daily.items] == ["New metro line opens in Pune today"]  # from og:title in <head>
    assert daily.items[0].snippet.startswith("The 12-km line")
    assert len(conftest.PAGE_HEAD_FETCHES) == 1  # old (80h) URL and non-article /about-us never fetched
    # second pass: the page is already known → not read again
    asyncio.run(go(known={daily.items[0].url_hash}))
    assert len(conftest.PAGE_HEAD_FETCHES) == 1


def test_conditional_get_returns_304_when_unchanged(settings):
    import httpx

    seen = []

    def handler(req):
        seen.append(req.headers.get("if-none-match"))
        if req.url.path == "/robots.txt":
            return httpx.Response(404)
        if req.headers.get("if-none-match") == '"v1"':
            return httpx.Response(304)
        return httpx.Response(200, text="<rss></rss>", headers={"etag": '"v1"', "content-type": "application/rss+xml"})

    async def go():
        async with Http(settings, transport=httpx.MockTransport(handler)) as http:
            a = await http.get("https://x.example/feed", conditional=True)
            b = await http.get("https://x.example/feed", conditional=True)
            c = await http.get("https://x.example/feed")  # unconditional → full body
            return a.status_code, b.status_code, c.status_code, http.not_modified

    assert asyncio.run(go()) == (200, 304, 200, 1)
    assert seen[-2:] == ['"v1"', None]


def test_cap_per_source(settings, transport):
    settings = settings.model_copy(update={"max_items_per_source": 2})

    async def go():
        async with Http(settings, transport=transport) as http:
            return await collect_all(settings, settings.load_sources()[:1], http)

    (res,) = asyncio.run(go())
    assert len(res.items) == 2


def test_article_url_check_is_fast_and_right():
    import time

    from pipeline.collect import looks_like_article

    toi = "/city/mumbai/" + "-".join(["word"] * 60) + "/articleshow/abc"
    t = time.perf_counter()
    for _ in range(2000):
        looks_like_article(toi)
    assert time.perf_counter() - t < 0.5, "must stay linear on long hyphenated slugs"
    assert looks_like_article("/india/rbi-keeps-repo-rate-unchanged/")
    assert looks_like_article("/news/articleshow/125678901.cms")
    assert looks_like_article("/2026/11/29/story")
    assert not looks_like_article("/about-us")
    assert not looks_like_article("/category/politics")


def test_other_language_headlines_are_dropped():
    from pipeline.collect import _article

    now = datetime.now(timezone.utc)
    src = _src(lang="hi", domain="prabhatkhabar.example")
    kw = dict(published=now, now=now, method="sitemap")
    assert _article(src, url="https://prabhatkhabar.example/a-1", title="कैलिफोर्निया में भूकंप के झटके", **kw)
    assert _article(src, url="https://prabhatkhabar.example/a-2", title="California earthquake: flights resume", **kw)
    assert _article(src, url="https://prabhatkhabar.example/a-3", title="California earthquake : విమానం ల్యాండ్", **kw) is None
    assert _article(src, url="https://prabhatkhabar.example/a-4", title="কলকাতায় বৃষ্টি, জলমগ্ন শহর", **kw) is None


def test_junk_rules():
    assert is_junk("https://x.in/web-stories/abc", "Anything")
    assert is_junk("https://x.in/news/1", "आज का राशिफल: मेष")
    assert not is_junk("https://x.in/india/budget-2026", "Budget 2026: what changes for you")
    # topic/section pages, with the nukta in either Unicode form
    assert is_junk("https://x.in/technology/tip-of-the-day", "टेक टिप्स एंड ट्रिक्स की सबसे ताज़ा खबर")
    assert is_junk("https://x.in/kavya/x", "मेरा शहर मेरा शायर की सबसे ताज़ा खबर")
    assert is_junk("https://x.in/kavya/y", "मेरा शहर मेरा शायर की सबसे ताज़ा खबर")
    assert is_junk("https://x.in/ipl-2024-points-table", "IPL 2024 Points Table, Indian Premier League News In Hindi")
    assert not is_junk("https://x.in/news/rbi-1", "आरबीआई ने रेपो दर स्थिर रखी, बाज़ार में तेज़ी")


def test_google_news_helpers():
    assert strip_publisher_suffix("RBI holds rates - The Hindu", "The Hindu") == "RBI holds rates"
    assert strip_publisher_suffix("Short - X") == "Short - X"
    import base64

    token = base64.urlsafe_b64encode(b"\x08\x13\"\x2ahttps://www.thehindu.com/news/a-1.ece\xd2\x01\x00").decode().rstrip("=")
    assert decode_article_url(f"https://news.google.com/rss/articles/{token}?oc=5") == "https://www.thehindu.com/news/a-1.ece"
