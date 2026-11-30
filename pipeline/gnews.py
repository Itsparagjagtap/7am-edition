"""Google News RSS fallback helpers.

Note: news.google.com/robots.txt currently disallows /rss/ and /articles/ for generic bots. The
collector routes these requests through the same robots.txt check as every other fetch, so this
fallback only activates if Google allows it (or a mirror/proxy you control serves the feed).
"""
from __future__ import annotations

import base64
import re
from urllib.parse import quote_plus

from .config import Source

HL = {"en": ("en-IN", "IN:en"), "hi": ("hi", "IN:hi"), "mr": ("mr", "IN:mr")}


def gnews_url(src: Source) -> str:
    hl, ceid = HL[src.lang]
    q = quote_plus(f"site:{src.domain} when:1d")
    return f"https://news.google.com/rss/search?q={q}&hl={hl}&gl=IN&ceid={ceid}"


def strip_publisher_suffix(title: str, publisher: str | None = None) -> str:
    """Google News titles look like 'Headline - Publisher'."""
    if publisher and title.endswith(" - " + publisher):
        return title[: -len(publisher) - 3].strip()
    head, sep, tail = title.rpartition(" - ")
    if sep and 0 < len(tail) <= 40 and len(head) >= 15:
        return head.strip()
    return title.strip()


def decode_article_url(link: str) -> str | None:
    """Decode legacy Google News article ids that embed the publisher URL in base64."""
    m = re.search(r"/(?:rss/)?articles/([A-Za-z0-9_\-]+)", link)
    if not m:
        return None
    token = m.group(1)
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4))
    except (ValueError, base64.binascii.Error):
        return None
    if b"AU_yqL" in raw[:12]:
        return None  # new-style id: needs Google's batchexecute endpoint (disallowed by robots.txt)
    found = re.search(rb"https?://[\x21-\x7e]+", raw)
    if not found:
        return None
    url = found.group(0).decode("ascii", "ignore")
    return re.split(r"[\x00-\x20\"'<>\\]", url)[0] or None
