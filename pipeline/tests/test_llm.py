import asyncio
import json

import httpx
import pytest

import pipeline.llm.base as base
from pipeline.classify_summarize import analyze_clusters
from pipeline.db import DB
from pipeline.dedupe_cluster import Cluster
from pipeline.llm.gemini import GeminiClient
from pipeline.llm.groq import GroqClient
from pipeline.models import Article
from pipeline.urls import url_hash

VALID = {
    "headline": {"en": "RBI holds repo rate at 6.5%", "hi": "आरबीआई ने रेपो दर 6.5% पर रखी", "mr": "रेपो दर ६.५ टक्क्यांवर कायम"},
    "summary": {"en": " ".join(["word"] * 50), "hi": " ".join(["शब्द"] * 50), "mr": " ".join(["शब्द"] * 50)},
    "content_type": "News", "section": "Economy",
    "exam": {"relevant": True, "exams": ["UPSC", "MPSC"], "subject": "Economy", "level": "Prelims",
             "why": "Monetary policy decision; note repo rate."},
    "keywords": ["RBI", "repo rate"],
}


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    async def fast(_s):
        return None
    monkeypatch.setattr(base.asyncio, "sleep", fast)


def gemini_reply(obj) -> dict:
    text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False)
    return {"candidates": [{"content": {"parts": [{"text": text}]}, "finishReason": "STOP"}]}


def payload():
    return {"primary": {"source": "Test Times", "lang": "en", "url": "https://x/1", "title": "RBI holds rate",
                        "text": "The RBI held its repo rate.", "snippet": ""},
            "others": [{"source": "Herald", "lang": "en", "title": "RBI pauses"}], "by_lang": {},
            "hints": {"content_type": None, "section": "Economy", "categories": []}}


def test_gemini_valid_json(settings):
    calls = []

    def handler(req: httpx.Request):
        calls.append(json.loads(req.content))
        assert req.headers["x-goog-api-key"] == "k"
        return httpx.Response(200, json=gemini_reply(VALID))

    s = settings.model_copy(update={"gemini_api_key": "k", "llm_provider": "gemini"})
    client = GeminiClient(s, transport=httpx.MockTransport(handler))
    out = asyncio.run(client.analyze(payload()))
    assert out.exam.subject == "Economy" and len(calls) == 1
    body = calls[0]
    assert body["generationConfig"]["responseMimeType"] == "application/json"


def test_gemini_retries_invalid_json_then_429_then_succeeds(settings):
    replies = iter([
        httpx.Response(200, json=gemini_reply("not json at all")),
        httpx.Response(429, json={"error": {"code": 429, "details": [{"retryDelay": "3s"}]}}),
        httpx.Response(200, json=gemini_reply(VALID)),
    ])
    s = settings.model_copy(update={"gemini_api_key": "k"})
    client = GeminiClient(s, transport=httpx.MockTransport(lambda r: next(replies)))
    out = asyncio.run(client.analyze(payload()))
    assert out.headline.en.startswith("RBI")
    assert client.calls == 3


def test_gemini_reasks_once_for_word_count(settings):
    too_long = json.loads(json.dumps(VALID))
    too_long["summary"]["en"] = " ".join(["word"] * 90)
    replies = iter([httpx.Response(200, json=gemini_reply(too_long)), httpx.Response(200, json=gemini_reply(VALID))])
    seen = []

    def handler(req):
        seen.append(json.loads(req.content))
        return next(replies)

    s = settings.model_copy(update={"gemini_api_key": "k"})
    out = asyncio.run(GeminiClient(s, transport=httpx.MockTransport(handler)).analyze(payload()))
    assert len(out.summary.en.split()) == 50
    assert "45-55 words" in seen[1]["contents"][-1]["parts"][0]["text"]


def test_gemini_model_fallback_on_404(settings):
    models = []

    def handler(req):
        models.append(req.url.path)
        if "bad-model" in req.url.path:
            return httpx.Response(404, json={"error": {"code": 404}})
        return httpx.Response(200, json=gemini_reply(VALID))

    s = settings.model_copy(update={"gemini_api_key": "k", "gemini_model": "bad-model"})
    asyncio.run(GeminiClient(s, transport=httpx.MockTransport(handler)).analyze(payload()))
    assert "bad-model" in models[0] and "bad-model" not in models[-1]


def test_groq_json_mode(settings):
    def handler(req):
        body = json.loads(req.content)
        assert body["response_format"] == {"type": "json_object"}
        assert body["messages"][0]["role"] == "system"
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(VALID)}}]})

    s = settings.model_copy(update={"groq_api_key": "g"})
    out = asyncio.run(GroqClient(s, transport=httpx.MockTransport(handler)).analyze(payload()))
    assert out.section == "Economy"


def _cluster(title="RBI holds rate"):
    url = f"https://x.example/{abs(hash(title))}"
    a = Article(url=url, url_hash=url_hash(url), source_id="t", source_name="Test Times", domain="x.example",
                lang="en", kind="print", title=title, snippet="The RBI held its repo rate steady today.")
    return Cluster(articles=[a], primary=a)


def test_cache_by_cluster_hash_and_quota_fallback(settings):
    db = DB(settings.db_path)
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        return httpx.Response(200, json=gemini_reply(VALID))

    s = settings.model_copy(update={"gemini_api_key": "k"})
    clusters = [_cluster("RBI holds rate"), _cluster("ISRO launches satellite")]
    client = GeminiClient(s, transport=httpx.MockTransport(handler))
    res1, st1 = asyncio.run(analyze_clusters(clusters, client, db, s))
    assert st1.stories_by_llm == 2 and calls["n"] == 2
    client2 = GeminiClient(s, transport=httpx.MockTransport(handler))
    res2, st2 = asyncio.run(analyze_clusters(clusters, client2, db, s))
    assert st2.cache_hits == 2 and calls["n"] == 2, "re-runs must not re-spend quota"

    # daily quota exhausted → remaining stories fall back to offline, run continues
    quota = GeminiClient(s, transport=httpx.MockTransport(
        lambda r: httpx.Response(429, json={"error": {"message": "Quota exceeded: GenerateRequestsPerDayPerProject"}})))
    res3, st3 = asyncio.run(analyze_clusters([_cluster("New story A"), _cluster("New story B")], quota, db, s))
    assert st3.quota_exhausted and st3.offline == 2 and len(res3) == 2
    db.close()
