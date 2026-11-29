"""Fresh synthetic controls for attribution and duplicate provenance."""

from types import SimpleNamespace

import numpy as np
import pytest

from src.similarity.baseline_matcher import BaselineSemanticMatcher
from src.similarity.embedding_matcher import SentenceEmbeddingMatcher
from src.similarity.evidence import evaluate_skill_evidence


@pytest.mark.parametrize(("text", "status", "reason"), [
    ("The supplier configured Redis for failover.", "insufficient_information", "third_party_experience"),
    ("The vendor built a service and configured Redis for the rollout.", "insufficient_information", "third_party_experience"),
    ("Supported the QA team that configured Redis.", "insufficient_information", "third_party_experience"),
    ("Observed another team operating Redis during a handover.", "insufficient_information", "third_party_experience"),
    ("The client never used Redis in production.", "insufficient_information", "third_party_experience"),
    ("Built Redis tooling with an external vendor.", "supported", "demonstrated_context"),
    ("Partnered with the platform team to deploy Redis.", "supported", "demonstrated_context"),
    ("The vendor configured Redis, but I operated Redis during live incidents.", "supported", "demonstrated_context"),
    ("Operated Redis while collaborating with another team.", "supported", "demonstrated_context"),
])
def test_candidate_action_controls(text, status, reason):
    [row] = evaluate_skill_evidence({"experience_summary": text}, {"required_skills": ["Redis"]})["evidence_breakdown"]
    assert (row["status"], row["verification_type"]) == (status, reason)


@pytest.mark.parametrize("method", ["lexical", "dense"])
def test_copying_skill_labels_and_project_prose_leaves_scores_and_evidence_equal(monkeypatch, method):
    matcher = BaselineSemanticMatcher()
    if method == "dense":
        matcher = SentenceEmbeddingMatcher()
        monkeypatch.setattr(matcher, "_get_tokenizer", lambda: None)
        monkeypatch.setattr(matcher, "_model", SimpleNamespace(
            encode=lambda chunks, **_: np.array([[1, len(chunk)] for chunk in chunks], dtype=np.float32)
        ))

    job = {"required_skills": ["Kubernetes", "Terraform"], "preferred_skills": ["Docker"]}
    base = {"skills": ["Kubernetes", "Docker"]}
    copies = {
        "skills": ["Kubernetes", "Docker", "K8s", "docker"],
        "headline": "K8s | Docker",
        "sections": {"skills": "Kubernetes, Docker\nK8s; Docker"},
    }
    for profile, duplicated in (
        (base, copies),
        (
            {**base, "sections": {"experience": "Built Docker images for nightly tests."}},
            {**copies, "sections": {**copies["sections"],
                                   "experience": "Built Docker images for nightly tests.",
                                   "projects": "Built Docker images for nightly tests."}},
        ),
    ):
        if isinstance(matcher, SentenceEmbeddingMatcher):
            assert matcher._chunk_candidate_profile(profile) == matcher._chunk_candidate_profile(duplicated)
        original, repeated = matcher.match(profile, job), matcher.match(duplicated, job)
        assert original.evidence_breakdown == repeated.evidence_breakdown
        assert original.raw_similarity == repeated.raw_similarity
        assert original.similarity_index == repeated.similarity_index
        assert original.diagnostics["candidate_chunks_count"] == repeated.diagnostics["candidate_chunks_count"]

    [terraform] = [row for row in matcher.match(copies, job).evidence_breakdown if row["requirement"] == "Terraform"]
    assert terraform["verification_type"] == "insufficient_material"
