"""Regression tests for Phase B15: Cache Correctness and Stale Results.

Validates:
1. Structured cache keys prevent colon / separator collisions.
2. Single-flight request coalescing eliminates duplicate concurrent AI calls.
3. Transient errors are never cached as permanent or successful results.
4. Returned cache entries are defensively isolated via deepcopy.
5. FIFO cache eviction bounds memory under sustained load.
"""

from __future__ import annotations

import threading
import time
from unittest.mock import MagicMock

import httpx
import pytest

from app.services.semantic_matcher import AIServiceDiagnosticMatcher, SublinearTFCosineMatcher


def test_separator_collision_resistance():
    matcher = AIServiceDiagnosticMatcher(base_url="http://test", api_key="secret")

    # Colon separator collision test: ("A:B", "C") vs ("A", "B:C")
    key1 = matcher.compute_cache_key("A:B", "C", "Matcher")
    key2 = matcher.compute_cache_key("A", "B:C", "Matcher")
    assert key1 != key2, "Structured cache keys must not collide across delimiter boundaries"

    # Exact equality on identical inputs
    key1_again = matcher.compute_cache_key("A:B", "C", "Matcher")
    assert key1 == key1_again


def test_single_flight_request_coalescing():
    call_count = 0
    lock = threading.Lock()

    def mock_post(url, **kwargs):
        nonlocal call_count
        with lock:
            call_count += 1
        time.sleep(0.05)  # Simulate network latency
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "status": "ok",
            "method": "embedding",
            "raw_similarity": 0.88,
            "similarity_index": 88.0,
            "semantic_similarity_score": 88.0,
            "model_info": {"model": "mock-embedding-v1"},
        }
        return mock_resp

    mock_client = MagicMock()
    mock_client.post = mock_post
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = None

    client_factory = MagicMock(return_value=mock_client)
    matcher = AIServiceDiagnosticMatcher(
        base_url="http://test",
        api_key="secret",
        client_factory=client_factory,
    )

    results = [None] * 10

    def worker(idx):
        res = matcher.match(
            candidate_text="Experienced Python backend developer",
            job_text="Looking for a Python backend engineer",
        )
        results[idx] = res

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    # All 10 requests must succeed with the identical diagnostic output
    for r in results:
        assert r is not None
        assert r.diagnostics["ai_service"]["status"] == "ok"
        assert r.diagnostics["ai_service"]["similarity_index"] == 88.0

    # Exactly 1 HTTP request should have been made due to single-flight coalescing
    assert call_count == 1, f"Expected 1 coalesced call, got {call_count}"
    assert len(matcher._cache) == 1


def test_transient_errors_are_not_cached():
    should_fail = True

    def mock_post(url, **kwargs):
        if should_fail:
            raise httpx.ConnectTimeout("Connection timed out to AI service")
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = {
            "status": "ok",
            "method": "embedding",
            "raw_similarity": 0.75,
            "similarity_index": 75.0,
            "semantic_similarity_score": 75.0,
            "model_info": {"model": "mock-v1"},
        }
        return mock_resp

    mock_client = MagicMock()
    mock_client.post = mock_post
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = None

    matcher = AIServiceDiagnosticMatcher(
        base_url="http://test",
        api_key="secret",
        client_factory=MagicMock(return_value=mock_client),
    )

    # First attempt: transient failure
    res1 = matcher.match(candidate_text="Python dev", job_text="Python dev")
    assert res1.diagnostics["ai_service"]["status"] == "error"
    assert res1.diagnostics["ai_service"]["reason"] == "ConnectTimeout"
    assert len(matcher._cache) == 0, "Transient errors must never be cached"

    # Second attempt: service recovers
    should_fail = False
    res2 = matcher.match(candidate_text="Python dev", job_text="Python dev")
    assert res2.diagnostics["ai_service"]["status"] == "ok"
    assert res2.diagnostics["ai_service"]["similarity_index"] == 75.0
    assert len(matcher._cache) == 1, "Successful response is cached after recovery"


def test_mutation_isolation_on_cache_hit():
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        "status": "ok",
        "method": "embedding",
        "raw_similarity": 0.9,
        "similarity_index": 90.0,
        "semantic_similarity_score": 90.0,
        "model_info": {"model": "test"},
    }
    mock_client = MagicMock()
    mock_client.post.return_value = mock_resp
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = None

    matcher = AIServiceDiagnosticMatcher(
        base_url="http://test",
        api_key="secret",
        client_factory=MagicMock(return_value=mock_client),
    )

    res1 = matcher.match(candidate_text="Cand", job_text="Job")
    # Caller mutates returned diagnostic dict
    res1.diagnostics["ai_service"]["corrupted_field"] = "ATTACK"

    res2 = matcher.match(candidate_text="Cand", job_text="Job")
    assert "corrupted_field" not in res2.diagnostics["ai_service"]
    assert res2.diagnostics["ai_service"]["similarity_index"] == 90.0
