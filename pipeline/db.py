"""SQLite storage. Only metadata, ≤300-char snippets and our own summaries are persisted."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .models import Article

SCHEMA = """
CREATE TABLE IF NOT EXISTS articles (
    url_hash     TEXT PRIMARY KEY,
    url          TEXT NOT NULL,
    source_id    TEXT NOT NULL,
    source_name  TEXT NOT NULL,
    domain       TEXT NOT NULL,
    lang         TEXT NOT NULL,
    kind         TEXT NOT NULL,
    title        TEXT NOT NULL,
    snippet      TEXT,
    categories   TEXT,
    published_at TEXT,
    collected_at TEXT NOT NULL,
    method       TEXT
);
CREATE INDEX IF NOT EXISTS idx_articles_time ON articles(collected_at);
CREATE TABLE IF NOT EXISTS llm_cache (
    key         TEXT PRIMARY KEY,
    provider    TEXT NOT NULL,
    model       TEXT,
    output_json TEXT NOT NULL,
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS runs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    stats_json  TEXT
);
CREATE TABLE IF NOT EXISTS embeddings (
    url_hash   TEXT NOT NULL,
    model      TEXT NOT NULL,
    vec        BLOB NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (url_hash, model)
);
"""


def _iso(dt: datetime | None) -> str | None:
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds") if dt else None


def _dt(s: str | None) -> datetime | None:
    return datetime.fromisoformat(s) if s else None


class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def close(self) -> None:
        self.conn.close()

    # ---------------------------------------------------------------- articles
    def upsert_articles(self, articles: list[Article]) -> int:
        rows = [
            (a.url_hash, a.url, a.source_id, a.source_name, a.domain, a.lang, a.kind, a.title,
             (a.snippet or "")[:300], json.dumps(a.categories, ensure_ascii=False), _iso(a.published_at),
             _iso(a.collected_at), a.method)
            for a in articles
        ]
        with self.conn:
            self.conn.executemany(
                """INSERT INTO articles VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(url_hash) DO UPDATE SET title=excluded.title, snippet=excluded.snippet,
                     categories=excluded.categories,
                     published_at=COALESCE(articles.published_at, excluded.published_at)""",
                rows,
            )
        return len(rows)

    def recent_articles(self, hours: int, now: datetime | None = None) -> list[Article]:
        now = now or datetime.now(timezone.utc)
        cutoff = _iso(now - timedelta(hours=hours))
        cur = self.conn.execute(
            "SELECT * FROM articles WHERE COALESCE(published_at, collected_at) >= ? ORDER BY collected_at DESC",
            (cutoff,),
        )
        return [
            Article(
                url=r["url"], url_hash=r["url_hash"], source_id=r["source_id"], source_name=r["source_name"],
                domain=r["domain"], lang=r["lang"], kind=r["kind"], title=r["title"], snippet=r["snippet"] or "",
                categories=json.loads(r["categories"] or "[]"), published_at=_dt(r["published_at"]),
                collected_at=_dt(r["collected_at"]), method=r["method"] or "rss",
            )
            for r in cur.fetchall()
        ]

    def known_hashes(self) -> set[str]:
        """Every article URL already stored (used to avoid re-reading pages we already have)."""
        return {r[0] for r in self.conn.execute("SELECT url_hash FROM articles")}

    def counts_by_source(self, hours: int, now: datetime | None = None) -> dict[str, int]:
        now = now or datetime.now(timezone.utc)
        cutoff = _iso(now - timedelta(hours=hours))
        cur = self.conn.execute(
            "SELECT source_name, COUNT(*) FROM articles WHERE COALESCE(published_at, collected_at) >= ? "
            "GROUP BY source_name", (cutoff,))
        return {name: n for name, n in cur.fetchall()}

    # ---------------------------------------------------------------- embedding cache
    def get_embeddings(self, hashes: list[str], model: str) -> dict[str, bytes]:
        out: dict[str, bytes] = {}
        for i in range(0, len(hashes), 900):  # SQLite variable limit
            chunk = hashes[i:i + 900]
            q = f"SELECT url_hash, vec FROM embeddings WHERE model=? AND url_hash IN ({','.join('?' * len(chunk))})"
            out.update({h: v for h, v in self.conn.execute(q, (model, *chunk))})
        return out

    def put_embeddings(self, vecs: dict[str, bytes], model: str) -> None:
        now = _iso(datetime.now(timezone.utc))
        with self.conn:
            self.conn.executemany("INSERT OR REPLACE INTO embeddings VALUES (?,?,?,?)",
                                  [(h, model, v, now) for h, v in vecs.items()])

    def purge(self, article_days: int = 1, cache_days: int = 14) -> None:
        now = datetime.now(timezone.utc)
        with self.conn:
            self.conn.execute("DELETE FROM articles WHERE collected_at < ?", (_iso(now - timedelta(days=article_days)),))
            self.conn.execute("DELETE FROM llm_cache WHERE created_at < ?", (_iso(now - timedelta(days=cache_days)),))
            self.conn.execute("DELETE FROM embeddings WHERE created_at < ?", (_iso(now - timedelta(days=article_days)),))

    # ---------------------------------------------------------------- LLM cache
    def cache_get(self, key: str) -> dict | None:
        row = self.conn.execute("SELECT output_json FROM llm_cache WHERE key=?", (key,)).fetchone()
        return json.loads(row["output_json"]) if row else None

    def cache_put(self, key: str, provider: str, model: str, output: dict) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT OR REPLACE INTO llm_cache VALUES (?,?,?,?,?)",
                (key, provider, model, json.dumps(output, ensure_ascii=False), _iso(datetime.now(timezone.utc))),
            )

    # ---------------------------------------------------------------- runs
    def start_run(self) -> int:
        with self.conn:
            cur = self.conn.execute("INSERT INTO runs(started_at) VALUES (?)", (_iso(datetime.now(timezone.utc)),))
        return int(cur.lastrowid)

    def finish_run(self, run_id: int, stats: dict) -> None:
        with self.conn:
            self.conn.execute(
                "UPDATE runs SET finished_at=?, stats_json=? WHERE id=?",
                (_iso(datetime.now(timezone.utc)), json.dumps(stats, ensure_ascii=False, default=str), run_id),
            )
