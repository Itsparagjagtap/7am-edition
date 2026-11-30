"""Provider-agnostic LLM interface: strict JSON, pydantic validation, retries, rate limiting."""
from __future__ import annotations

import asyncio
import json
import logging
import random
import re
import time
from abc import ABC, abstractmethod

from pydantic import ValidationError

from ..config import Settings
from ..models import CONTENT_TYPES, LANGS, LEVELS, SECTIONS, SUBJECTS, StoryAnalysis

log = logging.getLogger("7am.llm")

PROMPT_VERSION = "v1"
MIN_WORDS, MAX_WORDS = 40, 60
LANG_NAMES = {"en": "English", "hi": "Hindi", "mr": "Marathi"}

SYSTEM_PROMPT = f"""You are the editor of 7AM Edition, a free daily news digest for Indian readers and for students
preparing for the UPSC and MPSC civil-services exams. For each story you get one primary article and the
headlines other papers used for the same story. Write in simple, plain language that a Class 10 student
understands.

Return ONLY one JSON object (no markdown, no commentary) with exactly these keys:
{{
  "headline": {{"en": "...", "hi": "...", "mr": "..."}},
  "summary":  {{"en": "...", "hi": "...", "mr": "..."}},
  "content_type": one of {list(CONTENT_TYPES)},
  "section": one of {list(SECTIONS)},
  "exam": {{"relevant": true/false, "exams": subset of ["UPSC","MPSC"], "subject": one of {list(SUBJECTS)} or null,
           "level": one of {list(LEVELS)} or null, "why": "one short line"}},
  "keywords": ["3 to 6 short keywords"]
}}

Rules:
1. Every summary must be 45-55 words. Short sentences. Neutral tone. Facts only: add no opinion and no
   speculation. Do not copy sentences from the article; use your own words.
2. The Hindi (hi) and Marathi (mr) versions must read naturally in that language, written in Devanagari.
   Rewrite them; do not translate word by word. Keep names, numbers and dates exactly right.
3. Headlines: at most 12 words, factual, no clickbait, no ALL CAPS.
4. For Opinion, Editorial and Analysis pieces, summarise the author's argument: start with "The author
   argues..." (hi: "लेखक का तर्क है कि...", mr: "लेखकाचे म्हणणे आहे की..."). For editorials use "The editorial argues...".
5. content_type: follow the hint when one is given unless it is clearly wrong. News = straight reporting.
6. exam.relevant is true ONLY for real syllabus value: government policies and schemes, laws, bills, court
   judgments, constitutional bodies, economy data (RBI, GDP, inflation, budget, trade), international
   relations, defence and internal security, environment and climate, science and technology, geography and
   disasters, history, art and culture, social issues, and Maharashtra governance (MPSC). Celebrity news,
   crime, gossip, routine political statements or rallies, market tips and sports results are NOT relevant,
   except major events (Olympics, World Cup wins, national awards).
7. If relevant: exams = ["UPSC","MPSC"] for national topics, ["MPSC"] for Maharashtra-only topics; subject = the
   single best fit; level = "Prelims" (facts: schemes, places, species, reports, indices), "Mains" (issues,
   analysis, debates) or "Both"; why = one English line of at most 15 words saying what to note for the exam.
   If not relevant: relevant=false, exams=[], subject=null, level=null, why="".
8. Never invent facts that are not in the article text or the headlines given."""


class LLMError(Exception):
    pass


class RateLimited(LLMError):
    def __init__(self, retry_after: float | None = None, msg: str = "rate limited"):
        super().__init__(msg)
        self.retry_after = retry_after


class QuotaExhausted(LLMError):
    """Daily/free-tier quota used up: stop calling this provider for the rest of the run."""


class ModelNotFound(LLMError):
    pass


class RateLimiter:
    """Spaces calls to at most `per_minute` requests per minute."""

    def __init__(self, per_minute: int):
        self.interval = 60.0 / max(1, per_minute)
        self._lock = asyncio.Lock()
        self._next = 0.0

    async def acquire(self) -> None:
        async with self._lock:
            now = time.monotonic()
            wait = self._next - now
            if wait > 0:
                await asyncio.sleep(wait)
            self._next = max(now, self._next) + self.interval


def word_count(text: str) -> int:
    return len(text.split())


def parse_json_text(raw: str) -> dict:
    raw = raw.strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", raw, re.S)
    if fence:
        raw = fence.group(1)
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        raise json.JSONDecodeError("no JSON object found", raw, 0)
    return json.loads(raw[start:end + 1])


def summary_problems(analysis: StoryAnalysis) -> dict[str, int]:
    counts = {lang: word_count(getattr(analysis.summary, lang)) for lang in LANGS}
    return {lang: n for lang, n in counts.items() if not MIN_WORDS <= n <= MAX_WORDS}


def build_user_prompt(payload: dict) -> str:
    p = payload["primary"]
    hints = payload.get("hints", {})
    lines = [
        "STORY",
        f"Primary article: {p['source']} ({LANG_NAMES.get(p['lang'], p['lang'])}) — {p['url']}",
        f"Hints: content_type={hints.get('content_type') or 'unknown'}; section={hints.get('section') or 'unknown'}; "
        f"rss_categories={hints.get('categories') or []}; official_release={bool(hints.get('official'))}",
        f"Title: {p['title']}",
        "Text:",
        p.get("text") or "(full text unavailable — use the title and the other headlines)",
    ]
    others = payload.get("others") or []
    if others:
        lines.append("")
        lines.append("Also covered by:")
        lines.extend(f"- {o['source']} ({o['lang']}): {o['title']}" for o in others[:12])
    lines.append("")
    lines.append("Return the JSON object now.")
    return "\n".join(lines)


class LLMClient(ABC):
    provider = "base"

    def __init__(self, settings: Settings):
        self.s = settings
        self.model = ""
        self.limiter = RateLimiter(settings.llm_requests_per_min)
        self.calls = 0

    async def aclose(self) -> None:  # pragma: no cover - overridden where needed
        return None

    @abstractmethod
    async def _complete(self, system: str, messages: list[dict]) -> str:
        """Send a chat (role user/assistant) and return the raw text of the reply."""

    async def _call(self, system: str, messages: list[dict]) -> str:
        delay = 4.0
        for attempt in range(6):
            await self.limiter.acquire()
            try:
                self.calls += 1
                return await self._complete(system, messages)
            except RateLimited as e:
                wait = e.retry_after if e.retry_after else delay
                wait = min(wait, 90.0) + random.random()
                log.info("%s rate-limited; sleeping %.0fs (attempt %d)", self.provider, wait, attempt + 1)
                await asyncio.sleep(wait)
                delay = min(delay * 2, 90.0)
        raise LLMError("still rate-limited after retries")

    async def analyze(self, payload: dict) -> StoryAnalysis:
        messages: list[dict] = [{"role": "user", "content": build_user_prompt(payload)}]
        analysis: StoryAnalysis | None = None
        raw = ""
        for attempt in range(3):
            raw = await self._call(SYSTEM_PROMPT, messages)
            try:
                analysis = StoryAnalysis.model_validate(parse_json_text(raw))
                break
            except (json.JSONDecodeError, ValidationError) as e:
                err = str(e).replace("\n", " ")[:400]
                log.debug("invalid JSON from %s (attempt %d): %s", self.provider, attempt + 1, err)
                messages += [
                    {"role": "assistant", "content": raw[:4000]},
                    {"role": "user", "content": f"That reply was not valid for the schema: {err}\n"
                                                "Return ONLY the corrected JSON object."},
                ]
        if analysis is None:
            raise LLMError("invalid JSON after 3 attempts")

        problems = summary_problems(analysis)
        if problems:  # re-ask once for the word count
            detail = ", ".join(f"{lang}={n} words" for lang, n in problems.items())
            messages += [
                {"role": "assistant", "content": raw[:4000]},
                {"role": "user", "content": f"Summary lengths are off ({detail}). Rewrite every summary to "
                                            "45-55 words and return the full JSON object again."},
            ]
            try:
                retry = StoryAnalysis.model_validate(parse_json_text(await self._call(SYSTEM_PROMPT, messages)))
                if len(summary_problems(retry)) <= len(problems):
                    analysis = retry
            except (json.JSONDecodeError, ValidationError, LLMError) as e:
                log.debug("word-count retry failed: %s", e)
        return analysis
