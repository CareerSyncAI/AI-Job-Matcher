"""Shared test fixtures for CareerSync AI Services tests."""

from __future__ import annotations

import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient

from src.api.app import DEFAULT_DEV_KEY, app
from src.similarity.embedding_matcher import SentenceEmbeddingMatcher


@pytest.fixture
def offline_encoder(monkeypatch):
    """Provide deterministic vectors while exercising the normal dense matcher path."""
    def encode(chunks, **_options):
        vectors = np.zeros((len(chunks), 384), dtype=np.float32)
        for index, chunk in enumerate(chunks):
            text = chunk.casefold()
            vectors[index, :3] = [1.0, 2.0 * ("pytorch" in text), 2.0 * ("kubernetes" in text)]
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    def load(_model_id, *, local_files_only, **_options):
        assert local_files_only is True
        return SimpleNamespace(get_embedding_dimension=lambda: 384, encode=encode)

    monkeypatch.setitem(sys.modules, "sentence_transformers", SimpleNamespace(SentenceTransformer=load))
    monkeypatch.setattr(SentenceEmbeddingMatcher, "_get_tokenizer", lambda self: None)


@pytest.fixture
def client():
    """Environment-aware API test client fixture.

    Uses the CI/configured AI_SERVICE_API_KEY when provided in the environment,
    falling back to DEFAULT_DEV_KEY for standard local test runs.
    """
    test_key = os.getenv("AI_SERVICE_API_KEY", DEFAULT_DEV_KEY)
    return TestClient(app, headers={"X-AI-Service-Key": test_key})
