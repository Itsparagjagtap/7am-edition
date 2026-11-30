"""Offline fallback: no key, no network. Extractive ~50-word summary + rule-based labels.

For each language it uses the cluster's own article in that language when one exists
(cross-language clusters give real Hindi/Marathi text); otherwise the primary's language is used
and `summary_lang` records that.
"""
from __future__ import annotations

import re

from .. import rules
from ..config import Settings
from ..models import LANGS, StoryAnalysis
from .base import LLMClient

SENT_SPLIT = re.compile(r"(?<=[.!?।॥])\s+|\n+")
DATELINE = re.compile(
    r"^\s*(?:(?:[A-Z][A-Za-z.]+(?:[ ,]+[A-Z][A-Za-z.]+){0,3})"
    r"(?:\s*,\s*[A-Z][a-z]{2,8}\.?\s*\d{1,2})?\s*(?:\((?:PTI|IANS|ANI|Reuters|AFP|AP|UNI)\))?"
    r"|[ऀ-ॿ]{2,14}(?:\s*[,/]\s*[ऀ-ॿ\d]{1,12}){0,2}(?:\s*\([^)]{1,30}\))?)\s*[:–—-]\s+"
)
BOILER = re.compile(
    r"(also read|read more|click here|follow us|subscribe|download the app|ये भी पढ़ें|यह भी पढ़ें|हे पण वाचा|"
    r"हेही वाचा|अधिक वाचा|whatsapp|telegram|join our|copyright|all rights reserved|©|e-paper|epaper|"
    r"newsletter|google news|sign up|experience a more refined|for more (?:news|updates)|"
    r"\b(?:updated|published|last updated)\s*:|\d{4}-\d{2}-\d{2}T\d{2}:\d{2}|^by\s+[^|]{2,40}\|)",
    re.I,
)
STOP = {"The", "A", "An", "In", "On", "Of", "For", "To", "And", "With", "At", "By", "From", "As", "After",
        "Over", "Is", "Are", "Was", "Will", "How", "Why", "What", "Who", "Amid", "Its", "His", "Her", "This",
        "That", "Into", "Says", "Said", "New", "More", "Not", "But", "Or", "Be"}


def _sentences(text: str) -> list[str]:
    out = []
    for s in SENT_SPLIT.split(text or ""):
        s = " ".join(s.split())
        if len(s.split()) >= 4 and not BOILER.search(s):
            out.append(s)
    return out


def trim_words(text: str, limit: int) -> str:
    words = text.split()
    if len(words) <= limit:
        return text
    return " ".join(words[:limit]).rstrip(",;:–—-") + "…"


def extractive_summary(text: str, title: str = "", target: int = 50, max_words: int = 58,
                       min_words: int = 40) -> str:
    """First sentences of the article, trimmed to ~50 words."""
    body = (text or "").strip()
    if title and body.lower().startswith(title.lower()):
        body = body[len(title):].lstrip(" .:-–—\n")
    body = DATELINE.sub("", body, count=1)
    chosen: list[str] = []
    count = 0
    for s in _sentences(body):
        if title and s.lower() == title.lower():
            continue
        w = len(s.split())
        if count + w > max_words:
            if count < min_words:
                chosen.append(trim_words(s, max(target - count, 8)))
            break
        chosen.append(s)
        count += w
        if count >= 45:
            break
    summary = " ".join(chosen).strip()
    if not summary:
        summary = title or body[:300]
    return trim_words(summary, max_words + 2)


def _keywords(title: str) -> list[str]:
    words = re.findall(r"\b[A-Z][A-Za-z0-9&-]{2,}\b", title)
    out: list[str] = []
    for w in words:
        if w not in STOP and w not in out:
            out.append(w)
    return out[:5]


def analyze_offline(payload: dict) -> StoryAnalysis:
    p = payload["primary"]
    hints = payload.get("hints", {})
    by_lang: dict = payload.get("by_lang") or {}
    primary_lang = p["lang"]

    headline, summary, summary_lang = {}, {}, {}
    primary_summary = extractive_summary(p.get("text") or p.get("snippet") or "", p["title"])
    for lang in LANGS:
        version = by_lang.get(lang)
        if lang == primary_lang or version is None:
            headline[lang] = p["title"]
            summary[lang] = primary_summary
            summary_lang[lang] = primary_lang
        else:
            headline[lang] = version["title"]
            summary[lang] = extractive_summary(version.get("text") or version.get("snippet") or "", version["title"])
            summary_lang[lang] = lang

    all_titles = " ".join([p["title"]] + [o["title"] for o in payload.get("others", [])])
    content_type = hints.get("content_type") or "News"
    section = hints.get("section") or rules.section_for(p["url"], all_titles, p.get("snippet", ""),
                                                        hints.get("categories") or [])
    exam = rules.exam_for(p["url"], all_titles, (p.get("text") or "")[:1500], hints.get("categories") or [],
                          section, content_type, p["source"])
    if content_type in ("Opinion", "Editorial", "Analysis") and primary_lang == "en":
        lead = "The editorial argues: " if content_type == "Editorial" else "The author argues: "
        for lang in LANGS:
            if summary_lang[lang] == "en":
                summary[lang] = trim_words(lead + summary[lang], 62)

    return StoryAnalysis.model_validate({
        "headline": headline, "summary": summary, "content_type": content_type, "section": section,
        "exam": exam, "keywords": _keywords(p["title"]), "summary_lang": summary_lang,
    })


class OfflineClient(LLMClient):
    provider = "none"

    def __init__(self, settings: Settings):
        super().__init__(settings)
        self.model = "rules-v1"

    async def _complete(self, system: str, messages: list[dict]) -> str:  # pragma: no cover - unused
        raise NotImplementedError

    async def analyze(self, payload: dict) -> StoryAnalysis:
        return analyze_offline(payload)
