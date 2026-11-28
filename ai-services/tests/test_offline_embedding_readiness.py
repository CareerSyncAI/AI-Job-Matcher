"""Verify cached-only loading and concurrent startup failure behavior."""

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from types import SimpleNamespace

from src.similarity.embedding_matcher import SentenceEmbeddingMatcher


def test_cached_model_and_tokenizer_resolve_the_pinned_revision(monkeypatch):
    model_options, tokenizer_options = [], []
    tokenizer = SimpleNamespace()

    def load_model(model_id, **kwargs):
        model_options.append((model_id, kwargs))
        return SimpleNamespace(get_embedding_dimension=lambda: 384, tokenizer=tokenizer)

    def load_tokenizer(model_id, **kwargs):
        tokenizer_options.append((model_id, kwargs))
        return tokenizer

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=load_model))
    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace(
        AutoTokenizer=SimpleNamespace(from_pretrained=load_tokenizer),
    ))
    matcher = SentenceEmbeddingMatcher(cache_dir="demo-cache", device="cpu")
    assert not matcher.is_model_loaded()
    assert matcher._get_tokenizer() is tokenizer
    assert matcher._ensure_model_loaded() is matcher._ensure_model_loaded()
    assert model_options == [(matcher.model_id, {
        "device": "cpu", "local_files_only": True, "cache_folder": "demo-cache", "revision": matcher.model_revision,
    })]
    assert tokenizer_options == [(matcher.model_id, {
        "local_files_only": True, "cache_dir": "demo-cache", "revision": matcher.model_revision,
    })]


def test_concurrent_missing_cache_uses_one_initialization_attempt(monkeypatch):
    attempts = []
    start = Barrier(4)

    def missing_model(*_, **kwargs):
        attempts.append(kwargs)
        time.sleep(0.02)
        raise OSError("Snapshot missing from local cache")

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=missing_model))
    matcher = SentenceEmbeddingMatcher()
    profile, job = {"experience_summary": "Built Python forecasts."}, {"required_skills": ["Python"]}

    def match(_):
        start.wait(timeout=3)
        return matcher.match(profile, job)

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(match, range(4)))
    assert len(attempts) == 1
    assert attempts[0]["local_files_only"] is True
    assert not matcher.is_model_loaded()
    assert all(result.status == "fallback" for result in results)
    assert all("restart" in result.fallback_reason for result in results)
    assert all(result.evidence_breakdown == results[0].evidence_breakdown for result in results)
    assert len({result.raw_similarity for result in results}) == 1
