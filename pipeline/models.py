"""Shared data models: in-memory article records and the exported edition schema."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

LANGS = ("en", "hi", "mr")
CONTENT_TYPES = ("News", "Opinion", "Editorial", "Explainer", "Interview", "Analysis")
SECTIONS = (
    "Politics", "Economy", "Business", "World", "Sports", "Science & Tech", "Environment",
    "Health", "Education", "Entertainment", "Maharashtra", "City/Local", "Other",
)
SUBJECTS = (
    "Polity", "Economy", "Environment", "Geography", "History & Culture", "Science & Tech",
    "International Relations", "Security", "Social Issues", "Government Schemes", "Maharashtra GK",
)
LEVELS = ("Prelims", "Mains", "Both")

Lang = Literal["en", "hi", "mr"]
ContentType = Literal["News", "Opinion", "Editorial", "Explainer", "Interview", "Analysis"]
Section = Literal[
    "Politics", "Economy", "Business", "World", "Sports", "Science & Tech", "Environment",
    "Health", "Education", "Entertainment", "Maharashtra", "City/Local", "Other",
]
Subject = Literal[
    "Polity", "Economy", "Environment", "Geography", "History & Culture", "Science & Tech",
    "International Relations", "Security", "Social Issues", "Government Schemes", "Maharashtra GK",
]
Level = Literal["Prelims", "Mains", "Both"]


@dataclass
class Article:
    """One collected item. Only title/snippet/metadata are persisted; text lives in memory."""

    url: str
    url_hash: str
    source_id: str
    source_name: str
    domain: str
    lang: str
    kind: str
    title: str
    snippet: str = ""
    categories: list[str] = field(default_factory=list)
    published_at: Optional[datetime] = None
    collected_at: Optional[datetime] = None
    method: str = "rss"
    feed_text: str = ""  # full text if the feed carried it (content:encoded) — never stored
    text: str = ""  # extracted text — never stored

    @property
    def best_text(self) -> str:
        for candidate in (self.text, self.feed_text):
            if candidate and len(candidate.split()) >= 25:
                return candidate
        return self.snippet or ""


# ----------------------------------------------------------------------------------------
# Validation helpers shared by LLM output and export schema
# ----------------------------------------------------------------------------------------

_SECTION_ALIASES = {
    "science and tech": "Science & Tech", "science & technology": "Science & Tech",
    "science and technology": "Science & Tech", "science": "Science & Tech", "technology": "Science & Tech",
    "tech": "Science & Tech", "city": "City/Local", "local": "City/Local", "city / local": "City/Local",
    "international": "World", "nation": "Politics", "national": "Politics", "business & economy": "Economy",
    "finance": "Business", "markets": "Business", "lifestyle": "Other",
}
_SUBJECT_ALIASES = {
    "ir": "International Relations", "international relation": "International Relations",
    "history and culture": "History & Culture", "history": "History & Culture", "culture": "History & Culture",
    "science and tech": "Science & Tech", "science & technology": "Science & Tech",
    "science and technology": "Science & Tech", "internal security": "Security", "defence": "Security",
    "government scheme": "Government Schemes", "schemes": "Government Schemes", "maharashtra": "Maharashtra GK",
    "social issue": "Social Issues", "society": "Social Issues", "ecology": "Environment",
    "governance": "Polity", "polity & governance": "Polity",
}


def _canon(value, allowed: tuple[str, ...], aliases: dict[str, str]):
    if value is None:
        return value
    s = str(value).strip()
    for a in allowed:
        if s.lower() == a.lower():
            return a
    return aliases.get(s.lower(), s)


class LangText(BaseModel):
    en: str = Field(min_length=1)
    hi: str = Field(min_length=1)
    mr: str = Field(min_length=1)

    @field_validator("en", "hi", "mr", mode="before")
    @classmethod
    def _strip(cls, v):
        return " ".join(str(v or "").split())


class ExamTag(BaseModel):
    relevant: bool = False
    exams: list[Literal["UPSC", "MPSC"]] = Field(default_factory=list)
    subject: Optional[Subject] = None
    level: Optional[Level] = None
    why: str = ""

    @field_validator("exams", mode="before")
    @classmethod
    def _exams(cls, v):
        if not v:
            return []
        if isinstance(v, str):
            v = [v]
        out = []
        for x in v:
            x = str(x).strip().upper()
            if x in ("UPSC", "MPSC") and x not in out:
                out.append(x)
        return out

    @field_validator("subject", mode="before")
    @classmethod
    def _subject(cls, v):
        return _canon(v, SUBJECTS, _SUBJECT_ALIASES) if v else None

    @field_validator("level", mode="before")
    @classmethod
    def _level(cls, v):
        return _canon(v, LEVELS, {"prelim": "Prelims", "main": "Mains", "prelims & mains": "Both"}) if v else None

    @model_validator(mode="after")
    def _consistent(self):
        if not self.relevant:
            self.exams, self.subject, self.level, self.why = [], None, None, ""
        else:
            if self.subject is None:
                raise ValueError("exam.subject is required when exam.relevant is true")
            if not self.exams:
                self.exams = ["MPSC"] if self.subject == "Maharashtra GK" else ["UPSC", "MPSC"]
            if self.level is None:
                self.level = "Both"
        return self


class StoryAnalysis(BaseModel):
    """What the LLM (or the offline fallback) returns for one cluster."""

    headline: LangText
    summary: LangText
    content_type: ContentType
    section: Section
    exam: ExamTag
    keywords: list[str] = Field(default_factory=list)
    # offline mode only: which language each headline/summary is really written in
    summary_lang: Optional[dict[str, str]] = None

    @field_validator("content_type", mode="before")
    @classmethod
    def _ct(cls, v):
        return _canon(v, CONTENT_TYPES, {"explained": "Explainer", "op-ed": "Opinion", "column": "Opinion",
                                         "report": "News", "feature": "News"})

    @field_validator("section", mode="before")
    @classmethod
    def _section(cls, v):
        return _canon(v, SECTIONS, _SECTION_ALIASES)

    @field_validator("keywords", mode="before")
    @classmethod
    def _kw(cls, v):
        if isinstance(v, str):
            v = [p for p in v.split(",")]
        return [str(k).strip() for k in (v or []) if str(k).strip()][:8]


# ----------------------------------------------------------------------------------------
# Exported edition schema (web/public/editions/*.json)
# ----------------------------------------------------------------------------------------


class SourceRef(BaseModel):
    source: str
    domain: str
    lang: Lang
    url: str
    kind: str = "digital"
    icon: Optional[str] = None  # /favicons/<domain>.png when we have it
    native: Optional[str] = None  # paper name in Devanagari (searchable)


class Story(BaseModel):
    id: str
    headline: LangText
    summary: LangText
    summary_lang: dict[Lang, Lang]  # which language each text is actually written in
    content_type: ContentType
    section: Section
    exam: ExamTag
    keywords: list[str] = Field(default_factory=list)
    published_at: Optional[str] = None
    primary: SourceRef
    also_covered_by: list[SourceRef] = Field(default_factory=list)
    coverage_count: int = Field(ge=1)
    generated_by: str = "offline"


class Edition(BaseModel):
    date: str
    generated_at: str
    timezone: str = "Asia/Kolkata"
    llm_provider: str = "none"
    stats: dict = Field(default_factory=dict)
    stories: list[Story]
