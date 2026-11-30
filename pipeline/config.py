"""Settings loaded from environment / .env (validated with pydantic)."""
from __future__ import annotations

import json
import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, Field, field_validator

ROOT = Path(__file__).resolve().parent.parent
PIPELINE_DIR = ROOT / "pipeline"


class Source(BaseModel):
    name: str
    native: str | None = None  # name in Devanagari, so readers can search "लोकसत्ता" as well as "Loksatta"
    domain: str
    lang: Literal["en", "hi", "mr"]
    kind: Literal["print", "tv", "digital"] = "digital"
    region: str = ""
    feeds: list[str] = Field(default_factory=list)
    enabled: bool = True
    homepage: str | None = None

    @property
    def id(self) -> str:
        return "".join(c if c.isalnum() else "-" for c in self.name.lower()).strip("-")

    @property
    def host(self) -> str:
        return self.domain.split("/")[0].lower()

    @property
    def home_url(self) -> str:
        if self.homepage:
            return self.homepage
        host = self.host
        path = self.domain[len(host):]
        # bare registrable domains (thehindu.com, deshbandhu.co.in) usually live on www.
        labels = host.split(".")
        bare = len(labels) == 2 or (len(labels) == 3 and labels[-2] in {"co", "org", "gov", "net", "ac"})
        return f"https://{'www.' if bare else ''}{host}{path or '/'}"


class Settings(BaseModel):
    llm_provider: Literal["none", "gemini", "groq"] = "none"
    gemini_api_key: str = ""
    groq_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    groq_model: str = "llama-3.3-70b-versatile"
    llm_requests_per_min: int = 10
    llm_max_calls: int = 200
    max_items_per_source: int = 0  # 0 = no cap: keep every article a paper published in the window
    feeds_per_source: int = 80  # section feeds discovered per paper (homepage + its RSS index pages)
    plain_sitemap_pages: int = 0  # 0 = no cap; headline pages read for papers without feed/news sitemap
    cluster_threshold: float = 0.75
    timezone: str = "Asia/Kolkata"
    run_hour: int = 7
    run_minute: int = 0
    max_stories: int = 150
    hours_window: int = 24
    concurrency: int = 16
    per_host_concurrency: int = 4
    http_timeout: float = 15.0
    http_retries: int = 2
    embedder: Literal["auto", "st", "onnx", "tfidf"] = "auto"
    embedding_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    onnx_model_file: str = "onnx/model.onnx"
    keep_days: int = 0  # no archive on the site: keep only today's data files
    google_news_fallback: bool = True
    # Set USER_AGENT in .env to add your site/repo URL once the app is public.
    user_agent: str = "Mozilla/5.0 (compatible; SevenAMEditionBot/1.0; news digest; obeys robots.txt)"
    robots_token: str = "SevenAMEditionBot"  # RFC 9309 tokens allow only letters, '-' and '_'

    data_dir: Path = ROOT / "data"
    editions_dir: Path = ROOT / "web" / "public" / "editions"
    favicons_dir: Path = ROOT / "web" / "public" / "favicons"
    sources_file: Path = PIPELINE_DIR / "sources.json"
    report_file: Path = ROOT / "source_report.csv"

    @field_validator("llm_provider", mode="before")
    @classmethod
    def _lower(cls, v):
        return (v or "none").strip().lower()

    @property
    def db_path(self) -> Path:
        return self.data_dir / "7am_edition.db"

    @property
    def feed_cache_path(self) -> Path:
        return self.data_dir / "feed_cache.json"

    def load_sources(self) -> list[Source]:
        raw = json.loads(self.sources_file.read_text(encoding="utf-8"))
        return [Source(**s) for s in raw]


def _clean_env(value: str) -> str:
    # tolerate inline comments: "none   # none | gemini"
    if " #" in value:
        value = value.split(" #", 1)[0]
    return value.strip().strip('"').strip("'")


def load_settings(**overrides) -> Settings:
    load_dotenv(ROOT / ".env", override=False)
    values: dict = {}
    for name in Settings.model_fields:
        env = os.environ.get(name.upper())
        if env is not None and _clean_env(env) != "":
            values[name] = _clean_env(env)
    values.update({k: v for k, v in overrides.items() if v is not None})
    return Settings(**values)


def setup_logging(settings: Settings, verbose: bool = False) -> None:
    log_dir = settings.data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    root = logging.getLogger()
    if getattr(root, "_7am_configured", False):
        return
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%H:%M:%S")
    fileh = RotatingFileHandler(log_dir / "pipeline.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8")
    fileh.setFormatter(fmt)
    root.addHandler(fileh)
    if sys.stdout is not None:  # no console when started hidden by Task Scheduler (pythonw)
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(fmt)
        root.addHandler(console)
    for noisy in ("httpx", "httpcore", "trafilatura", "htmldate", "urllib3", "huggingface_hub", "filelock"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    root._7am_configured = True  # type: ignore[attr-defined]
