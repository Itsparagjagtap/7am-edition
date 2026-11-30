"""Groq (free tier) via its OpenAI-compatible chat completions API."""
from __future__ import annotations

import logging

import httpx

from ..config import Settings
from .base import LLMClient, LLMError, ModelNotFound, QuotaExhausted, RateLimited

log = logging.getLogger("7am.llm.groq")

URL = "https://api.groq.com/openai/v1/chat/completions"
FALLBACK_MODELS = ["llama-3.3-70b-versatile", "openai/gpt-oss-120b", "llama-3.1-8b-instant"]


class GroqClient(LLMClient):
    provider = "groq"

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        super().__init__(settings)
        if not settings.groq_api_key:
            raise LLMError("GROQ_API_KEY is not set")
        self.models = list(dict.fromkeys([settings.groq_model, *FALLBACK_MODELS]))
        self.model = self.models[0]
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=15.0), transport=transport)

    async def aclose(self) -> None:
        await self.client.aclose()

    async def _complete(self, system: str, messages: list[dict]) -> str:
        while True:
            try:
                return await self._complete_once(system, messages)
            except ModelNotFound:
                idx = self.models.index(self.model)
                if idx + 1 >= len(self.models):
                    raise
                log.warning("Groq model %s unavailable; trying %s", self.model, self.models[idx + 1])
                self.model = self.models[idx + 1]

    async def _complete_once(self, system: str, messages: list[dict]) -> str:
        body = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "temperature": 0.3,
            "max_tokens": 2048,
            "response_format": {"type": "json_object"},
        }
        try:
            r = await self.client.post(URL, json=body, headers={"Authorization": f"Bearer {self.s.groq_api_key}"})
        except httpx.HTTPError as e:
            raise RateLimited(5.0, f"network: {type(e).__name__}") from e
        try:
            data = r.json()
        except ValueError:
            data = {}
        err = (data.get("error") or {}) if isinstance(data, dict) else {}
        message = str(err.get("message", "")).lower()
        if r.status_code == 429:
            if "per day" in message or "(tpd)" in message or "(rpd)" in message:
                raise QuotaExhausted("Groq daily free-tier quota exhausted")
            retry = r.headers.get("retry-after")
            raise RateLimited(float(retry) if retry and retry.replace(".", "").isdigit() else None)
        if r.status_code == 404 or err.get("code") in ("model_not_found", "model_decommissioned"):
            raise ModelNotFound(self.model)
        if r.status_code in (500, 502, 503, 504):
            raise RateLimited(8.0, f"Groq HTTP {r.status_code}")
        if r.status_code in (401, 403):
            raise QuotaExhausted(f"Groq auth error {r.status_code}: check GROQ_API_KEY")
        if r.status_code != 200:
            raise LLMError(f"Groq HTTP {r.status_code}: {str(data)[:300]}")
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError) as e:
            raise LLMError(f"Groq malformed reply: {str(data)[:300]}") from e
