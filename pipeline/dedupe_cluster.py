"""Step 3 · Group duplicate stories across papers and languages.

Embeds `title + first 300 chars` with paraphrase-multilingual-MiniLM-L12-v2 so that Marathi,
Hindi and English reports of the same event land together, then runs average-linkage
agglomerative clustering on cosine distance with threshold (1 - CLUSTER_THRESHOLD).

Embedding backends (EMBEDDER=auto tries them in order):
  st    sentence-transformers (torch)
  onnx  the model's official ONNX export via onnxruntime + tokenizers (same vectors, no torch)
  tfidf hashed char n-grams (last-resort, same-language only)
"""
from __future__ import annotations

import hashlib
import logging
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import rules
from .config import Settings
from .models import Article

log = logging.getLogger("7am.cluster")


# ----------------------------------------------------------------------------- embedders


class STEmbedder:
    name = "sentence-transformers"

    def __init__(self, model: str):
        from sentence_transformers import SentenceTransformer  # noqa: WPS433

        self.model = SentenceTransformer(model, device="cpu")

    def encode(self, texts: list[str]) -> np.ndarray:
        return np.asarray(self.model.encode(texts, batch_size=64, normalize_embeddings=True,
                                            show_progress_bar=False), dtype=np.float32)


def download_model_file(repo: str, filename: str, cache_dir: Path) -> Path:
    """Fetch one file from the Hugging Face Hub over plain HTTPS (cached; resumable via .part)."""
    import httpx

    target = cache_dir / repo.replace("/", "__") / filename
    if target.exists() and target.stat().st_size > 0:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{repo}/resolve/main/{filename}"
    tmp = target.with_suffix(target.suffix + ".part")
    log.info("downloading %s (one-time)…", url)
    with httpx.stream("GET", url, follow_redirects=True, timeout=httpx.Timeout(60.0, connect=20.0)) as r:
        r.raise_for_status()
        with tmp.open("wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
    tmp.replace(target)
    return target


class OnnxEmbedder:
    name = "onnx"

    def __init__(self, repo: str, onnx_file: str, cache_dir: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        model_path = download_model_file(repo, onnx_file, cache_dir)
        tok = Tokenizer.from_file(str(download_model_file(repo, "tokenizer.json", cache_dir)))
        tok.enable_truncation(max_length=128)  # sentence_bert_config.json max_seq_length
        pad_id = tok.token_to_id("<pad>")
        tok.enable_padding(pad_id=1 if pad_id is None else pad_id, pad_token="<pad>")
        self.tok = tok
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = max(1, (os.cpu_count() or 2))
        opts.log_severity_level = 3
        self.sess = ort.InferenceSession(str(model_path), opts, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.sess.get_inputs()}

    def encode(self, texts: list[str], batch_size: int = 64) -> np.ndarray:
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)
        order = np.argsort([len(t) for t in texts])  # similar lengths per batch → less padding
        chunks = []
        for start in range(0, len(texts), batch_size):
            idx = order[start:start + batch_size]
            enc = self.tok.encode_batch([texts[i] for i in idx])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feeds = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self.inputs:
                feeds["token_type_ids"] = np.zeros_like(ids)
            hidden = self.sess.run(None, feeds)[0]
            m = mask[..., None].astype(np.float32)
            chunks.append((idx, (hidden * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)))
        dim = chunks[0][1].shape[1]
        out = np.zeros((len(texts), dim), dtype=np.float32)
        for idx, emb in chunks:
            out[idx] = emb
        out /= np.clip(np.linalg.norm(out, axis=1, keepdims=True), 1e-12, None)
        return out


class HashEmbedder:
    """Hashed character 3–5-grams. Works anywhere; does not link different languages."""

    name = "tfidf"
    # char n-gram cosine runs lower than semantic similarity for the same story
    threshold_offset = -0.25

    def __init__(self, dim: int = 4096):
        self.dim = dim

    def encode(self, texts: list[str]) -> np.ndarray:
        X = np.zeros((len(texts), self.dim), dtype=np.float32)
        for row, text in enumerate(texts):
            t = f" {' '.join(text.lower().split())} "
            for n in (3, 4, 5):
                for i in range(len(t) - n + 1):
                    h = int.from_bytes(hashlib.blake2b(t[i:i + n].encode(), digest_size=4).digest(), "little")
                    X[row, h % self.dim] += 1.0
        X = np.log1p(X)
        X /= np.clip(np.linalg.norm(X, axis=1, keepdims=True), 1e-12, None)
        return X


def get_embedder(settings: Settings):
    order = {"auto": ["st", "onnx", "tfidf"], "st": ["st", "onnx", "tfidf"],
             "onnx": ["onnx", "tfidf"], "tfidf": ["tfidf"]}[settings.embedder]
    for kind in order:
        try:
            if kind == "st":
                return STEmbedder(settings.embedding_model)
            if kind == "onnx":
                return OnnxEmbedder(settings.embedding_model, settings.onnx_model_file,
                                    settings.data_dir / "models")
            return HashEmbedder()
        except Exception as e:  # ImportError, OSError (blocked DLL), network errors...
            log.debug("embedder %s unavailable (%s: %s)", kind, type(e).__name__, str(e)[:120])
    return HashEmbedder()


def embed_text(a: Article) -> str:
    """title + first 300 chars of the snippet.

    No '. ' joiner and no trailing full stop: with this model a lone Latin '.' after Devanagari
    text dominates mean pooling and pulls unrelated Hindi/Marathi headlines together (0.1 → 0.75).
    """
    title = a.title.strip().rstrip(".").strip()
    snippet = (a.snippet or "")[:300].strip().rstrip(".").strip()
    return f"{title}\n{snippet}" if snippet else title


# ----------------------------------------------------------------------------- clustering


DENSE_LIMIT = 3000  # above this many articles, cluster block-wise (a full distance matrix would not fit)
BLOCK = 1024


def cluster_labels(emb: np.ndarray, threshold: float, dense_limit: int = DENSE_LIMIT) -> np.ndarray:
    """Average-linkage agglomerative clustering on cosine distance; distance cut = 1 - threshold.

    For large inputs this is computed exactly but block-wise: average linkage can only merge two groups
    if at least one pair across them is ≥ threshold, so every final cluster lies inside one connected
    component of the "similarity ≥ threshold" graph. We find those components with chunked matrix
    products + union-find, then run average linkage inside each component.
    """
    n = len(emb)
    if n <= dense_limit:
        return _average_linkage(emb, threshold)
    parent = np.arange(n)

    def find(i: int) -> int:
        root = i
        while parent[root] != root:
            root = parent[root]
        while parent[i] != root:
            parent[i], i = root, parent[i]
        return root

    emb32 = emb.astype(np.float32, copy=False)
    for start in range(0, n, BLOCK):
        sims = emb32[start:start + BLOCK] @ emb32.T
        rows, cols = np.nonzero(sims >= threshold)
        rows = rows + start
        keep = cols > rows
        for a, b in zip(rows[keep].tolist(), cols[keep].tolist()):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
    roots = np.array([find(i) for i in range(n)])
    order = np.argsort(roots, kind="stable")
    groups = np.split(order, np.flatnonzero(np.diff(roots[order])) + 1)
    labels = np.empty(n, dtype=int)
    next_label = 0
    for members in groups:
        if len(members) == 1:
            labels[members] = next_label
            next_label += 1
            continue
        sub = (_average_linkage(emb[members], threshold) if len(members) <= 4 * dense_limit
               else _greedy_labels(emb[members], threshold))
        labels[members] = sub + next_label
        next_label += int(sub.max()) + 1
    return labels


def _average_linkage(emb: np.ndarray, threshold: float) -> np.ndarray:
    n = len(emb)
    if n == 0:
        return np.zeros(0, dtype=int)
    if n == 1:
        return np.zeros(1, dtype=int)
    cut = 1.0 - threshold
    try:
        from sklearn.cluster import AgglomerativeClustering

        model = AgglomerativeClustering(n_clusters=None, metric="cosine", linkage="average",
                                        distance_threshold=cut)
        return model.fit_predict(emb)
    except Exception as e:
        log.debug("sklearn unavailable (%s); using scipy", type(e).__name__)
    try:
        from scipy.cluster.hierarchy import fcluster, linkage

        Z = linkage(emb.astype(np.float64), method="average", metric="cosine")
        labels = fcluster(Z, t=cut, criterion="distance") - 1
        _, dense = np.unique(labels, return_inverse=True)  # make labels 0..k-1
        return dense.astype(int)
    except Exception as e:
        log.warning("scipy unavailable (%s); using greedy clustering", type(e).__name__)
    return _greedy_labels(emb, threshold)


def _greedy_labels(emb: np.ndarray, threshold: float) -> np.ndarray:
    labels = -np.ones(len(emb), dtype=int)
    centroids: list[np.ndarray] = []
    members: list[list[int]] = []
    for i, v in enumerate(emb):
        if centroids:
            sims = np.array([c @ v for c in centroids])
            j = int(sims.argmax())
            if sims[j] >= threshold:
                members[j].append(i)
                c = emb[members[j]].mean(axis=0)
                centroids[j] = c / max(np.linalg.norm(c), 1e-12)
                labels[i] = j
                continue
        centroids.append(v.copy())
        members.append([i])
        labels[i] = len(centroids) - 1
    return labels


@dataclass
class Cluster:
    articles: list[Article]
    primary: Article | None = None
    meta: dict = field(default_factory=dict)  # hints / pre-classification

    @property
    def sources(self) -> list[str]:
        return list(dict.fromkeys(a.source_name for a in self.articles))

    @property
    def coverage_count(self) -> int:
        return len(self.sources)

    @property
    def langs(self) -> list[str]:
        return sorted({a.lang for a in self.articles})

    @property
    def latest(self) -> datetime:
        return max((a.published_at or a.collected_at or datetime.now(timezone.utc)) for a in self.articles)

    @property
    def key(self) -> str:
        p = self.primary or self.articles[0]
        return p.url_hash

    def provisional_primary(self) -> Article:
        return max(self.articles, key=lambda a: (a.kind == "print", len(a.best_text), a.method != "google_news"))


def embed_articles(articles: list[Article], settings: Settings, embedder=None, db=None) -> tuple[np.ndarray, object]:
    """Vectors for all articles. Semantic vectors (ONNX and sentence-transformers give the same ones) are
    cached per article in the DB, so the model only runs on articles it has never seen."""
    key = f"semantic:{getattr(settings, 'embedding_model', '')}"
    cached: dict[str, bytes] = {}
    if db is not None and embedder is None:
        cached = db.get_embeddings([a.url_hash for a in articles], key)
    missing = [a for a in articles if a.url_hash not in cached]
    if missing or embedder is not None:
        embedder = embedder or get_embedder(settings)
    if embedder is not None and getattr(embedder, "name", "") == "tfidf":
        return embedder.encode([embed_text(a) for a in articles]), embedder  # never mix with cached vectors
    new: dict[str, np.ndarray] = {}
    if missing:
        vecs = embedder.encode([embed_text(a) for a in missing])
        new = {a.url_hash: v for a, v in zip(missing, vecs)}
        if db is not None:
            db.put_embeddings({h: v.astype(np.float16).tobytes() for h, v in new.items()}, key)
    rows = []
    for a in articles:
        if a.url_hash in new:
            rows.append(new[a.url_hash].astype(np.float32))
        else:
            rows.append(np.frombuffer(cached[a.url_hash], dtype=np.float16).astype(np.float32))
    emb = np.vstack(rows)
    emb /= np.clip(np.linalg.norm(emb, axis=1, keepdims=True), 1e-12, None)
    return emb, embedder or _CachedOnly()


class _CachedOnly:
    name = "onnx (cached)"


def build_clusters(articles: list[Article], settings: Settings, embedder=None, db=None) -> tuple[list[Cluster], str]:
    if not articles:
        return [], "none"
    emb, embedder = embed_articles(articles, settings, embedder, db)
    threshold = settings.cluster_threshold + getattr(embedder, "threshold_offset", 0.0)
    labels = cluster_labels(emb, threshold)
    groups: dict[int, list[int]] = {}
    for i, lab in enumerate(labels):
        groups.setdefault(int(lab), []).append(i)
    clusters = []
    for idx in groups.values():
        centroid = emb[idx].mean(axis=0)
        centroid /= max(float(np.linalg.norm(centroid)), 1e-12)
        clusters.append(Cluster(articles=[articles[i] for i in idx], meta={"centroid": centroid}))
    # one paper rarely runs the same story many times; keep its best copy plus at most one more
    for c in clusters:
        per_source: dict[str, list[Article]] = {}
        for a in c.articles:
            per_source.setdefault(a.source_id, []).append(a)
        if any(len(v) > 2 for v in per_source.values()):
            trimmed = []
            for v in per_source.values():
                trimmed.extend(sorted(v, key=lambda a: len(a.best_text), reverse=True)[:2])
            c.articles = trimmed
    return clusters, embedder.name


# ----------------------------------------------------------------------------- selection


def pre_score(c: Cluster, now: datetime) -> float:
    rep = c.provisional_primary()
    hint = rules.content_type_hint(rep.url, rep.title, rep.categories)
    section = rules.section_for(rep.url, rep.title, rep.snippet, rep.categories)
    exam = rules.exam_for(rep.url, rep.title, rep.snippet, rep.categories, section, hint or "News", rep.source_name)
    c.meta.update(hint=hint, section=section, exam_pre=exam)
    age_h = max(0.0, (now - c.latest).total_seconds() / 3600)
    score = 10.0 * c.coverage_count + 3.0 * (len(c.langs) - 1)
    score += 8.0 if exam["relevant"] else 0.0
    if hint in ("Editorial", "Explainer", "Analysis") and rep.kind == "print":
        score += 7.0
    elif hint in ("Opinion", "Interview"):
        score += 3.0
    if "pib" in rep.source_name.lower():
        score += 6.0
    score += max(0.0, (24 - age_h) / 6)
    if rules.is_routine(rep.title):
        score -= 15.0
    if section in ("Entertainment", "Sports") and c.coverage_count == 1:
        score -= 3.0
    if len(rep.best_text.split()) < 20:
        score -= 2.0
    return score


_HINT_URL = re.compile(r"/(editorials?|opinions?|explained|explainers?|analysis|interviews?|columns?)(/|-|$)", re.I)


def _shortlist(clusters: list[Cluster], max_stories: int) -> list[Cluster]:
    """With a full day of every paper (15k+ clusters) the rule-based scoring is the slow part, so keep
    only plausible edition candidates: all multi-paper stories, all editorials/explainers/official
    releases, and the most recent single-paper stories."""
    if len(clusters) <= max_stories * 30:
        return clusters
    keep: list[Cluster] = []
    singles: list[Cluster] = []
    for c in clusters:
        a = c.articles[0]
        if c.coverage_count > 1 or _HINT_URL.search(a.url) or "pib" in a.source_name.lower():
            keep.append(c)
        else:
            singles.append(c)
    singles.sort(key=lambda c: c.latest, reverse=True)
    return keep + singles[: max_stories * 20]


REDUNDANCY_FLOOR = 0.6  # centroid similarity above which a story starts to look like a repeat
REDUNDANCY_PENALTY = 15.0


def select_clusters(clusters: list[Cluster], max_stories: int, now: datetime | None = None) -> list[Cluster]:
    """Rank clusters for the edition.

    Greedy maximal-marginal-relevance: each pick is penalised by its similarity to stories already
    chosen (so 40 angles on one bill don't crowd out everything else), while keeping a mix of
    languages and sections among single-paper stories.
    """
    now = now or datetime.now(timezone.utc)
    if not clusters:
        return []
    clusters = _shortlist(clusters, max_stories)
    for c in clusters:
        c.meta["score"] = pre_score(c, now)
    pool = sorted(clusters, key=lambda c: c.meta["score"], reverse=True)[: max(max_stories * 8, 50)]
    base = np.array([c.meta["score"] for c in pool], dtype=np.float64)
    have_centroids = all("centroid" in c.meta for c in pool)
    C = np.vstack([c.meta["centroid"] for c in pool]) if have_centroids else None
    max_sim = np.zeros(len(pool))
    available = np.ones(len(pool), dtype=bool)
    lang_cap = max(1, int(max_stories * 0.5))
    section_cap = max(1, int(max_stories * 0.3))
    lang_count: dict[str, int] = {}
    section_count: dict[str, int] = {}
    chosen: list[int] = []
    deferred: list[int] = []

    while len(chosen) < max_stories and available.any():
        adjusted = base - REDUNDANCY_PENALTY * np.clip((max_sim - REDUNDANCY_FLOOR) / (1 - REDUNDANCY_FLOOR), 0, 1)
        adjusted[~available] = -np.inf
        i = int(adjusted.argmax())
        available[i] = False
        c = pool[i]
        lang = c.provisional_primary().lang
        sec = c.meta.get("section", "Other")
        if c.coverage_count == 1 and (lang_count.get(lang, 0) >= lang_cap or section_count.get(sec, 0) >= section_cap):
            deferred.append(i)
            continue
        chosen.append(i)
        lang_count[lang] = lang_count.get(lang, 0) + 1
        section_count[sec] = section_count.get(sec, 0) + 1
        if C is not None:
            max_sim = np.maximum(max_sim, C @ C[i])
    for i in deferred:
        if len(chosen) >= max_stories:
            break
        chosen.append(i)
    return [pool[i] for i in chosen]


def describe(c: Cluster, width: int = 90) -> str:
    lines = [f"[{c.coverage_count} papers · {', '.join(c.langs)}]"]
    for a in c.articles[:6]:
        lines.append(f"   - ({a.lang}) {a.source_name}: {a.title[:width]}")
    if len(c.articles) > 6:
        lines.append(f"   … +{len(c.articles) - 6} more")
    return "\n".join(lines)


def sample_clusters(clusters: list[Cluster], n: int = 5) -> list[Cluster]:
    multi = [c for c in clusters if c.coverage_count > 1]
    cross = sorted([c for c in multi if len(c.langs) > 1], key=lambda c: -c.coverage_count)
    rest = sorted([c for c in multi if len(c.langs) == 1], key=lambda c: -c.coverage_count)
    picks = cross[:3] + rest[: max(0, n - min(3, len(cross)))]
    return picks[:n]


if __name__ == "__main__":  # python -m pipeline.dedupe_cluster  → pre-download the model (make setup)
    import sys

    from .config import load_settings, setup_logging

    _settings = load_settings()
    setup_logging(_settings)
    _emb = get_embedder(_settings)
    _v = _emb.encode(["RBI keeps repo rate unchanged", "आरबीआई ने रेपो दर में कोई बदलाव नहीं किया",
                      "रिझर्व्ह बँकेने रेपो दरात बदल केला नाही"])
    print(f"embedder={_emb.name}  en-hi={_v[0] @ _v[1]:.2f}  en-mr={_v[0] @ _v[2]:.2f}")
    sys.exit(0)
