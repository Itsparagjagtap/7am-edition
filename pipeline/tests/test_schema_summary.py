import json

import pytest
from pydantic import ValidationError

from pipeline.llm.base import parse_json_text, summary_problems, word_count
from pipeline.llm.offline import analyze_offline, extractive_summary
from pipeline.models import Edition, ExamTag, StoryAnalysis
from pipeline.rules import content_type_hint, exam_for, section_for

from .conftest import RBI_PARAS

GOOD = {
    "headline": {"en": "RBI holds repo rate", "hi": "आरबीआई ने रेपो दर स्थिर रखी", "mr": "रिझर्व्ह बँकेचा रेपो दर कायम"},
    "summary": {"en": " ".join(["word"] * 50), "hi": " ".join(["शब्द"] * 48), "mr": " ".join(["शब्द"] * 52)},
    "content_type": "news",
    "section": "Science and Technology",
    "exam": {"relevant": True, "exams": ["upsc", "MPSC", "SSC"], "subject": "IR", "level": "prelim", "why": "x"},
    "keywords": "RBI, repo, inflation",
}


def test_story_analysis_normalises_aliases():
    a = StoryAnalysis.model_validate(GOOD)
    assert a.content_type == "News"
    assert a.section == "Science & Tech"
    assert a.exam.subject == "International Relations"
    assert a.exam.level == "Prelims"
    assert a.exam.exams == ["UPSC", "MPSC"]
    assert a.keywords == ["RBI", "repo", "inflation"]


def test_story_analysis_rejects_bad_values():
    bad = json.loads(json.dumps(GOOD))
    bad["content_type"] = "Gossip"
    with pytest.raises(ValidationError):
        StoryAnalysis.model_validate(bad)
    bad = json.loads(json.dumps(GOOD))
    bad["summary"]["hi"] = ""
    with pytest.raises(ValidationError):
        StoryAnalysis.model_validate(bad)
    bad = json.loads(json.dumps(GOOD))
    bad["exam"]["subject"] = None  # relevant=true needs a subject
    with pytest.raises(ValidationError):
        StoryAnalysis.model_validate(bad)


def test_exam_not_relevant_is_cleared():
    e = ExamTag.model_validate({"relevant": False, "exams": ["UPSC"], "subject": "Polity", "level": "Both", "why": "x"})
    assert e.exams == [] and e.subject is None and e.level is None and e.why == ""


def test_word_count_check():
    a = StoryAnalysis.model_validate(GOOD)
    assert summary_problems(a) == {}
    long = json.loads(json.dumps(GOOD))
    long["summary"]["en"] = " ".join(["word"] * 75)
    long["summary"]["mr"] = "छोटा सारांश"
    probs = summary_problems(StoryAnalysis.model_validate(long))
    assert probs == {"en": 75, "mr": 2}


def test_extractive_summary_is_about_fifty_words():
    text = " ".join(RBI_PARAS)
    s = extractive_summary(text, "RBI keeps repo rate unchanged")
    assert 40 <= word_count(s) <= 60
    assert s.startswith("The Reserve Bank")


def test_extractive_summary_devanagari_and_dateline():
    text = ("मुंबई: राज्य सरकारने विदर्भात नवीन व्याघ्र प्रकल्प जाहीर केला आहे। हा प्रकल्प वन्यजीव मार्गाचे संरक्षण करेल। "
            "स्थानिक गावांशी होणारा संघर्ष कमी होईल, असे अधिकाऱ्यांनी सांगितले। ") * 3
    s = extractive_summary(text)
    assert not s.startswith("मुंबई:")  # dateline stripped
    assert word_count(s) <= 60


def test_parse_json_text_handles_fences():
    assert parse_json_text('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_text('Sure! {"a": {"b": 2}} hope this helps') == {"a": {"b": 2}}


def test_rules_content_type_section_exam():
    assert content_type_hint("https://x.in/opinion/editorial/abc", "Title", []) == "Editorial"
    assert content_type_hint("https://x.in/explained/what-is-x", "What is X", []) == "Explainer"
    assert content_type_hint("https://x.in/news/1", "Interview: The minister on reforms", []) == "Interview"
    assert content_type_hint("https://x.in/news/1", "Plain report", []) is None
    assert section_for("https://x.in/sports/cricket/1", "India win") == "Sports"
    assert section_for("https://x.in/news/1", "Mumbai civic body passes budget") == "Maharashtra"
    sec = section_for("https://x.in/news/1", "RBI keeps repo rate unchanged as inflation eases")
    assert sec == "Economy"
    ex = exam_for("https://x.in/news/1", "RBI keeps repo rate unchanged as inflation eases", "", [], sec, "News")
    assert ex["relevant"] and ex["subject"] == "Economy"
    gossip = exam_for("https://x.in/entertainment/1", "Actor spotted at airport", "", [], "Entertainment", "News")
    assert not gossip["relevant"]
    drama = exam_for("https://x.in/news/1", "Rahul meets Stalin, urges DMK to oppose delimitation bill", "", [],
                     "Politics", "News")
    assert not drama["relevant"], "routine political manoeuvring is not syllabus content"


def test_offline_analysis_uses_native_language_versions():
    payload = {
        "primary": {"source": "Test Times", "lang": "en", "url": "https://x.in/business/rbi",
                    "title": "RBI keeps repo rate unchanged", "text": " ".join(RBI_PARAS), "snippet": ""},
        "others": [{"source": "Test Batmya", "lang": "mr", "title": "रिझर्व्ह बँकेने रेपो दर कायम ठेवला"}],
        "by_lang": {"mr": {"source": "Test Batmya", "title": "रिझर्व्ह बँकेने रेपो दर कायम ठेवला",
                           "text": "रिझर्व्ह बँकेच्या पतधोरण समितीने रेपो दरात कोणताही बदल केला नाही.", "snippet": ""}},
        "hints": {"content_type": None, "section": None, "categories": []},
    }
    a = analyze_offline(payload)
    assert a.summary_lang == {"en": "en", "hi": "en", "mr": "mr"}
    assert a.headline.mr.startswith("रिझर्व्ह")
    assert a.exam.relevant and a.exam.subject == "Economy"


def test_edition_schema_roundtrip():
    story = {
        "id": "abc", "headline": GOOD["headline"], "summary": GOOD["summary"],
        "summary_lang": {"en": "en", "hi": "hi", "mr": "mr"}, "content_type": "News", "section": "Economy",
        "exam": {"relevant": False}, "keywords": [], "published_at": "2026-11-29T01:00:00Z",
        "primary": {"source": "The Hindu", "domain": "thehindu.com", "lang": "en", "url": "https://x"},
        "also_covered_by": [{"source": "Loksatta", "domain": "loksatta.com", "lang": "mr", "url": "https://y"}],
        "coverage_count": 2, "generated_by": "offline",
    }
    ed = Edition.model_validate({"date": "2026-11-29", "generated_at": "2026-11-29T01:30:00Z", "stories": [story]})
    assert ed.stories[0].coverage_count == 2
    bad = dict(story, coverage_count=0)
    with pytest.raises(ValidationError):
        Edition.model_validate({"date": "2026-11-29", "generated_at": "x", "stories": [bad]})
