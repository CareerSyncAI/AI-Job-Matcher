from __future__ import annotations

import concurrent.futures
from unittest.mock import MagicMock, patch

from app.services.semantic_matcher import (
    _MAX_DIAGNOSTIC_CACHE_ENTRIES,
    AIServiceDiagnosticMatcher,
    BaseSemanticMatcher,
    SemanticMatchResult,
)


class DummyCustomMatcher(BaseSemanticMatcher):
    @property
    def scoring_matcher_id(self) -> str:
        return "CustomModelV2"

    def match(
        self,
        *,
        candidate_text: str,
        job_text: str,
        candidate_skills: list[str] | None = None,
        job_skills: list[str] | None = None,
    ) -> SemanticMatchResult:
        return SemanticMatchResult(
            similarity_score=75.0,
            alignment_grade="Moderate",
            matched_concepts=["Python"],
            missing_concepts=[],
            model_version="custom-v2",
            confidence="high",
            diagnostics={},
        )


def _mock_success_response():
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = {
        "status": "ok",
        "method": "embedding",
        "raw_similarity": 0.85,
        "similarity_index": 85.0,
        "semantic_similarity_score": 85.0,
        "model_info": {"model": "text-embedding-3-small"},
        "diagnostics": {"latency_ms": 15.0},
    }
    return resp


def test_cache_key_incorporates_scoring_matcher_id():
    """Verify different scoring matchers do not collide on the same candidate/job text."""
    matcher_default = AIServiceDiagnosticMatcher(base_url="http://mock-ai:8001", api_key="test-key")
    matcher_custom = AIServiceDiagnosticMatcher(
        base_url="http://mock-ai:8001",
        api_key="test-key",
        fallback_matcher=DummyCustomMatcher(),
    )

    cand_text = "Software Engineer with Python skills"
    job_text = "Seeking Python Engineer"

    with patch("httpx.Client.post", return_value=_mock_success_response()) as mock_post:
        res1 = matcher_default.match(candidate_text=cand_text, job_text=job_text)
        assert res1.diagnostics["ai_service"]["status"] == "ok"
        assert mock_post.call_count == 1

        # Match with custom matcher: despite identical text, different scoring_matcher_id means cache key differs
        res2 = matcher_custom.match(candidate_text=cand_text, job_text=job_text)
        assert res2.diagnostics["ai_service"]["status"] == "ok"
        assert mock_post.call_count == 2

        # Verify keys stored in each matcher's internal cache
        key1 = next(iter(matcher_default._cache.keys()))
        key2 = next(iter(matcher_custom._cache.keys()))
        assert key1 != key2


def test_cache_mutation_isolation():
    """Verify modifying returned diagnostics in-place does not corrupt the matcher's internal cache."""
    matcher = AIServiceDiagnosticMatcher(base_url="http://mock-ai:8001", api_key="test-key")
    cand_text = "Python engineer"
    job_text = "Python role"

    with patch("httpx.Client.post", return_value=_mock_success_response()):
        res1 = matcher.match(candidate_text=cand_text, job_text=job_text)
        original_sim = res1.diagnostics["ai_service"]["raw_similarity"]
        assert original_sim == 0.85

        # Malicious or accidental in-place mutation of result dict
        res1.diagnostics["ai_service"]["raw_similarity"] = 999.0
        res1.diagnostics["ai_service"]["corrupted_key"] = "MUTATED"

        # Subsequent retrieval from cache
        res2 = matcher.match(candidate_text=cand_text, job_text=job_text)
        assert res2.diagnostics["ai_service"]["raw_similarity"] == 0.85
        assert "corrupted_key" not in res2.diagnostics["ai_service"]


def test_concurrent_cache_access():
    """Verify concurrent threads calling match() do not trigger race conditions or dict mutation errors."""
    matcher = AIServiceDiagnosticMatcher(base_url="http://mock-ai:8001", api_key="test-key")

    with patch("httpx.Client.post", return_value=_mock_success_response()):
        def _worker(thread_idx: int):
            # Interleave common query with thread-unique query to exercise both read hits and writes
            cand = f"Candidate engineer {thread_idx % 3}"
            job = f"Job requirement {thread_idx % 3}"
            res = matcher.match(candidate_text=cand, job_text=job)
            assert res.diagnostics["ai_service"]["status"] == "ok"
            return True

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
            futures = [executor.submit(_worker, i) for i in range(40)]
            results = [f.result() for f in futures]
            assert all(results)


def test_cache_eviction_bounded():
    """Verify cache size never exceeds _MAX_DIAGNOSTIC_CACHE_ENTRIES under load."""
    matcher = AIServiceDiagnosticMatcher(base_url="http://mock-ai:8001", api_key="test-key")

    with patch("httpx.Client.post", return_value=_mock_success_response()):
        # Fill cache past cap
        for i in range(_MAX_DIAGNOSTIC_CACHE_ENTRIES + 20):
            matcher.match(candidate_text=f"Candidate text variant {i}", job_text=f"Job text variant {i}")

        assert len(matcher._cache) == _MAX_DIAGNOSTIC_CACHE_ENTRIES
