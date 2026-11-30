from pipeline.robots import parse_robots
from pipeline.urls import belongs_to, canonical_key, clean_url, url_hash


def test_clean_url_strips_tracking_and_fragment():
    u = "HTTPS://WWW.Example.com:443/news/story-1.html?utm_source=rss&utm_medium=x&id=42&fbclid=abc#comments"
    assert clean_url(u) == "https://www.example.com/news/story-1.html?id=42"


def test_clean_url_keeps_meaningful_query():
    u = "https://pib.gov.in/PressReleasePage.aspx?PRID=2087654&utm_campaign=x"
    assert clean_url(u) == "https://pib.gov.in/PressReleasePage.aspx?PRID=2087654"


def test_clean_url_resolves_relative():
    assert clean_url("/india/story", base="https://site.in/home/") == "https://site.in/india/story"
    assert clean_url("//cdn.site.in/a") == "https://cdn.site.in/a"


def test_canonical_key_equivalences():
    variants = [
        "https://www.site.in/a/b-123/",
        "http://site.in/a/b-123",
        "https://m.site.in/a/b-123?utm_source=whatsapp",
        "https://site.in/a/b-123/amp",
        "https://site.in/a/b-123#top",
    ]
    keys = {canonical_key(v) for v in variants}
    assert keys == {"site.in/a/b-123"}
    assert len({url_hash(v) for v in variants}) == 1


def test_canonical_key_sorts_query_and_differs_by_id():
    assert canonical_key("https://x.in/p?b=2&a=1") == canonical_key("https://x.in/p?a=1&b=2")
    assert url_hash("https://x.in/p?id=1") != url_hash("https://x.in/p?id=2")


def test_belongs_to_with_path_domains():
    assert belongs_to("https://www.bbc.com/hindi/articles/c123", "bbc.com/hindi")
    assert not belongs_to("https://www.bbc.com/marathi/articles/c123", "bbc.com/hindi")
    assert belongs_to("https://hindi.news18.com/news/x", "news18.com")
    assert not belongs_to("https://evilnews18.com/x", "news18.com")


def test_robots_longest_match_wins():
    rb = parse_robots("User-agent: *\nDisallow: /\nAllow: /rss/\nAllow: /$\n", "SevenAMEditionBot")
    assert rb.can_fetch("https://x.in/rss/top.xml")
    assert rb.can_fetch("https://x.in/")
    assert not rb.can_fetch("https://x.in/articles/1")


def test_robots_wildcards_and_specific_agent():
    text = """
User-agent: *
Disallow: /*.pdf$
Disallow: /search?

User-agent: SevenAMEditionBot
Disallow: /private/

Sitemap: https://x.in/news-sitemap.xml
"""
    ours = parse_robots(text, "SevenAMEditionBot")
    assert not ours.can_fetch("https://x.in/private/a")
    assert ours.can_fetch("https://x.in/file.pdf")  # our group replaces the * group
    generic = parse_robots(text, "OtherBot")
    assert not generic.can_fetch("https://x.in/docs/file.pdf")
    assert generic.can_fetch("https://x.in/docs/file.pdf?x=1")
    assert not generic.can_fetch("https://x.in/search?q=1")
    assert ours.sitemaps == ["https://x.in/news-sitemap.xml"]


def test_robots_allow_wins_tie_and_empty_disallow():
    rb = parse_robots("User-agent: *\nDisallow: /a\nAllow: /a\n", "SevenAMEditionBot")
    assert rb.can_fetch("https://x.in/a")
    rb2 = parse_robots("User-agent: *\nDisallow:\n", "SevenAMEditionBot")
    assert rb2.can_fetch("https://x.in/anything")
