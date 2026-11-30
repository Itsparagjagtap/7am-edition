import json
from datetime import datetime, timezone

import numpy as np
import pytest

from pipeline.dedupe_cluster import (Cluster, HashEmbedder, OnnxEmbedder, build_clusters, cluster_labels,
                                     embed_text, select_clusters)
from pipeline.models import Article
from pipeline.urls import url_hash

from .conftest import FIXTURES, ROOT


def _art(title, source, lang="en", kind="print", snippet=""):
    url = f"https://{source.lower().replace(' ', '')}.example/{abs(hash(title))}"
    return Article(url=url, url_hash=url_hash(url), source_id=source.lower(), source_name=source, domain="x",
                   lang=lang, kind=kind, title=title, snippet=snippet, collected_at=datetime.now(timezone.utc))


def _unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.linalg.norm(v)


def test_cluster_labels_groups_by_threshold():
    emb = np.vstack([
        _unit([1, 0.05, 0]), _unit([1, 0.1, 0.02]), _unit([0.98, 0, 0.1]),   # group A
        _unit([0, 1, 0.05]), _unit([0.05, 1, 0]),                             # group B
        _unit([0, 0, 1]),                                                     # singleton
    ])
    labels = cluster_labels(emb, threshold=0.75)
    assert labels[0] == labels[1] == labels[2]
    assert labels[3] == labels[4]
    assert len({labels[0], labels[3], labels[5]}) == 3


def _partition(labels):
    groups: dict[int, set[int]] = {}
    for i, lab in enumerate(labels):
        groups.setdefault(int(lab), set()).add(i)
    return sorted(sorted(g) for g in groups.values())


def test_blockwise_clustering_matches_dense():
    """The scalable path (for 20k+ articles a day) must give exactly the same clusters."""
    rng = np.random.default_rng(7)
    centres = rng.normal(size=(40, 32))
    pts = [c + rng.normal(scale=0.35, size=(rng.integers(1, 9), 32)) for c in centres]
    emb = np.vstack(pts + [rng.normal(size=(60, 32))])
    emb /= np.linalg.norm(emb, axis=1, keepdims=True)
    dense = cluster_labels(emb, 0.75)
    block = cluster_labels(emb, 0.75, dense_limit=10)  # force the block-wise path
    assert _partition(dense) == _partition(block)
    assert len(set(dense)) < len(emb)  # there really were clusters to find


def test_embedding_cache_runs_model_once(settings, monkeypatch):
    import pipeline.dedupe_cluster as dc
    from pipeline.db import DB

    calls = []

    class FakeSemantic:
        name = "onnx"

        def encode(self, texts):
            calls.append(len(texts))
            return HashEmbedder().encode(texts)

    monkeypatch.setattr(dc, "get_embedder", lambda s: FakeSemantic())
    db = DB(settings.db_path)
    arts = [_art(f"Headline number {i} about the budget", f"P{i}") for i in range(5)]
    dc.build_clusters(arts, settings, db=db)
    dc.build_clusters(arts + [_art("A brand new story about ISRO", "Q")], settings, db=db)
    assert calls == [5, 1], "second run embeds only the one new article"
    db.close()


def test_cluster_labels_edge_cases():
    assert cluster_labels(np.zeros((0, 4)), 0.75).shape == (0,)
    assert list(cluster_labels(_unit([1, 0])[None, :], 0.75)) == [0]


def test_embed_text_has_no_trailing_full_stop():
    # A lone Latin '.' after Devanagari text collapses unrelated headlines with this model.
    a = _art("महाराष्ट्रात नवीन व्याघ्र प्रकल्प.", "X", "mr")
    assert not embed_text(a).endswith(".")
    b = _art("Headline", "X", snippet="Some snippet text.")
    assert embed_text(b) == "Headline\nSome snippet text"


def test_hash_embedder_clusters_same_language_duplicates():
    arts = [
        _art("RBI keeps repo rate unchanged at 6.5%, raises growth forecast", "Paper A"),
        _art("RBI keeps repo rate unchanged at 6.5 per cent, raises growth forecast", "Paper B"),
        _art("India and Japan sign semiconductor supply chain pact", "Paper B"),
        _art("Cricket: India win second T20 to lead series", "Paper C"),
    ]

    class S:  # minimal settings stand-in
        cluster_threshold = 0.75
        embedder = "tfidf"

    clusters, name = build_clusters(arts, S, embedder=HashEmbedder())
    assert name == "tfidf"
    sizes = sorted(len(c.articles) for c in clusters)
    assert sizes == [1, 1, 2]
    rbi = next(c for c in clusters if len(c.articles) == 2)
    assert rbi.coverage_count == 2 and "centroid" in rbi.meta


def _onnx_or_skip():
    model_dir = ROOT / "data" / "models" / "sentence-transformers__paraphrase-multilingual-MiniLM-L12-v2"
    if not (model_dir / "onnx" / "model.onnx").exists():
        pytest.skip("embedding model not downloaded (run: python -m pipeline.dedupe_cluster)")
    try:
        return OnnxEmbedder("sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2", "onnx/model.onnx",
                            ROOT / "data" / "models")
    except Exception as e:  # onnxruntime unavailable on this platform
        pytest.skip(f"onnxruntime unavailable: {e}")


def test_multilingual_model_links_languages_on_fixtures():
    emb = _onnx_or_skip()
    data = json.loads((FIXTURES / "cluster_headlines.json").read_text(encoding="utf-8"))
    titles, truth = [], []
    for gi, group in enumerate(data["groups"]):
        titles += group
        truth += [gi] * len(group)
    for si, t in enumerate(data["singletons"]):
        titles.append(t)
        truth.append(100 + si)
    langs = ["mr" if any(w in t for w in ("च्या", "ला", "चा", "आहे", "केला")) else "x" for t in titles]
    arts = [_art(t, f"P{i}", lang=l) for i, (t, l) in enumerate(zip(titles, langs))]
    vecs = emb.encode([embed_text(a) for a in arts])
    labels = cluster_labels(vecs, 0.75)
    # each true group lands in a single cluster (EN + HI + MR together)…
    for gi in range(len(data["groups"])):
        assert len({labels[i] for i, t in enumerate(truth) if t == gi}) == 1, f"group {gi} split"
    # …and unrelated Devanagari headlines stay apart
    single_labels = [labels[i] for i, t in enumerate(truth) if t >= 100]
    assert len(set(single_labels)) == len(single_labels)


def test_select_clusters_prefers_coverage_and_diversity():
    now = datetime.now(timezone.utc)
    big = Cluster(articles=[_art("Budget session begins in Parliament", f"P{i}") for i in range(5)],
                  meta={"centroid": _unit([1, 0, 0])})
    near_dupe = Cluster(articles=[_art("Budget session: Parliament begins", "Q1"), _art("x budget", "Q2")],
                        meta={"centroid": _unit([1, 0.02, 0])})
    other = Cluster(articles=[_art("ISRO launches new satellite", "R1"), _art("ISRO satellite launch", "R2")],
                    meta={"centroid": _unit([0, 1, 0])})
    picked = select_clusters([near_dupe, other, big], max_stories=2, now=now)
    assert picked[0] is big
    assert picked[1] is other, "a near-duplicate of an already chosen story should lose to a fresh topic"
