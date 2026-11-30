"""Google Gemini (free tier) via the REST API — no SDK needed."""
from __future__ import annotations

import logging
import re

import httpx

from ..config import Settings
from .base import LLMClient, LLMError, ModelNotFound, QuotaExhausted, RateLimited

log = logging.getLogger("7am.llm.gemini")

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
FALLBACK_MODELS = ["gemini-2.5-flash", "gemini-flash-latest", "gemini-2.0-flash"]


def _retry_delay(body: dict) -> float | None:
    for d in (body.get("error", {}) or {}).get("details", []) or []:
        delay = d.get("retryDelay")
        if delay:
            m = re.match(r"([\d.]+)s", str(delay))
            if m:
                return float(m.group(1))
    return None


def _is_daily_quota(body: dict) -> bool:
    text = str(body).lower()
    return "perday" in text or "per day" in text or "requestsperday" in text


class GeminiClient(LLMClient):
    provider = "gemini"

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        super().__init__(settings)
        if not settings.gemini_api_key:
            raise LLMError("GEMINI_API_KEY is not set")
        self.models = list(dict.fromkeys([settings.gemini_model, *FALLBACK_MODELS]))
        self.model = self.models[0]
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=15.0), transport=transport)

    async def aclose(self) -> None:
        await self.client.aclose()

    def _body(self, system: str, messages: list[dict]) -> dict:
        config: dict = {"temperature": 0.3, "responseMimeType": "application/json", "maxOutputTokens": 4096}
        if "2.5-flash" in self.model:
            config["thinkingConfig"] = {"thinkingBudget": 0}  # summaries don't need thinking tokens
        return {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user" if m["role"] == "user" else "model", "parts": [{"text": m["content"]}]}
                         for m in messages],
            "generationConfig": config,
        }

    async def _complete(self, system: str, messages: list[dict]) -> str:
        while True:
            try:
                return await self._complete_once(system, messages)
            except ModelNotFound:
                idx = self.models.index(self.model)
                if idx + 1 >= len(self.models):
                    raise
                log.warning("Gemini model %s unavailable; trying %s", self.model, self.models[idx + 1])
                self.model = self.models[idx + 1]

    async def _complete_once(self, system: str, messages: list[dict]) -> str:
        try:
            r = await self.client.post(URL.format(model=self.model), json=self._body(system, messages),
                                       headers={"x-goog-api-key": self.s.gemini_api_key})
        except httpx.HTTPError as e:
            raise RateLimited(5.0, f"network: {type(e).__name__}") from e
        try:
            body = r.json()
        except ValueError:
            body = {}
        if r.status_code == 429:
            if _is_daily_quota(body):
                raise QuotaExhausted("Gemini daily free-tier quota exhausted")
            raise RateLimited(_retry_delay(body))
        if r.status_code == 404:
            raise ModelNotFound(self.model)
        if r.status_code in (500, 502, 503, 504):
            raise RateLimited(8.0, f"Gemini HTTP {r.status_code}")
        if r.status_code in (401, 403):
            raise QuotaExhausted(f"Gemini auth error {r.status_code}: check GEMINI_API_KEY")
        if r.status_code != 200:
            raise LLMError(f"Gemini HTTP {r.status_code}: {str(body)[:300]}")
        try:
            cand = body["candidates"][0]
            parts = cand.get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        except (KeyError, IndexError) as e:
            raise LLMError(f"Gemini returned no candidates: {str(body)[:300]}") from e
        if not text:
            raise LLMError(f"Gemini empty reply (finishReason={cand.get('finishReason')})")
        return text
