"""LLM providers. Choose with LLM_PROVIDER=none|gemini|groq."""
from __future__ import annotations

import logging

from ..config import Settings
from .base import LLMClient, LLMError, QuotaExhausted
from .offline import OfflineClient

log = logging.getLogger("7am.llm")


def make_llm(settings: Settings) -> LLMClient:
    provider = settings.llm_provider
    try:
        if provider == "gemini":
            from .gemini import GeminiClient

            return GeminiClient(settings)
        if provider == "groq":
            from .groq import GroqClient

            return GroqClient(settings)
    except LLMError as e:
        log.warning("LLM provider %s unavailable (%s) — using offline mode", provider, e)
    return OfflineClient(settings)


__all__ = ["LLMClient", "LLMError", "QuotaExhausted", "OfflineClient", "make_llm"]
