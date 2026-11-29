"""Regression tests for Phase B14: Final Backend Evidence Correctness.

Validates:
1. Synthetic evidence challenge cases (negation, learning, third-party, quoted, bare, demonstration, historical recovery, contradiction, declaration).
2. Required vs preferred requirement behavior.
3. Span fidelity and claim provenance.
4. Acronym disambiguation context bounded by section boundaries.
5. Ingestion and recognition of Airflow, Kafka, and Machine Learning.
6. Bounded adversarial regex performance (CodeQL Alert #17 compliance).
"""

from __future__ import annotations

import time
from types import SimpleNamespace as N

import pytest

from app.models.enums import EvaluatedSkillStatus
from app.services.evaluation import DeterministicEvaluationEngine
from app.services.scoring import Weights
from app.services.taxonomy import (
    _HISTORICAL_NEGATION_RE,
    _LATER_POSITIVE_RE,
    _LEARNING_ONLY_RE,
    _QUOTED_REQUIREMENT_RE,
    _THIRD_PARTY_RE,
    taxonomy,
)


class FixedRelevance:
    def match(self, **kwargs):
        return N(
            similarity_score=100.0,
            matched_concepts=[],
            missing_concepts=[],
            diagnostics={},
        )


def _eval(body="", declared=(), *, fastapi_required=True):
    base = "Built Python tools for internal operations."
    resume = N(extracted_text=f"{base}\n{body}" if body else base)
    candidate = N(
        total_experience_years=2.0,
        education={"skills": list(declared)},
        name="Synthetic candidate",
        headline="",
    )
    job = N(
        title="Backend Engineer",
        description="Build and maintain Python web services.",
        skills=[
            N(name="Python", required=True),
            N(name="FastAPI", required=fastapi_required),
        ],
        experience_min_years=0,
        education_required="Any",
    )
    result = DeterministicEvaluationEngine(semantic_matcher=FixedRelevance()).evaluate(
        job=job,
        candidate=candidate,
        resume=resume,
        weights=Weights(35, 30, 20, 15),
    )
    return result, resume.extracted_text


@pytest.mark.parametrize(
    ("body", "declared", "exp_skills", "exp_overall", "exp_fastapi_matched"),
    [
        ("", [], 50.0, 82.5, False),
        ("No experience with FastAPI.", [], 50.0, 82.5, False),
        ("Currently learning FastAPI.", [], 50.0, 82.5, False),
        ("The company built a FastAPI platform.", [], 50.0, 82.5, False),
        ('The job posting says "FastAPI required".', [], 50.0, 82.5, False),
        ("FastAPI is listed in the project README.", [], 50.0, 82.5, False),
        ("Built a FastAPI service for internal document search.", [], 100.0, 100.0, True),
        ("Previously I had no experience with FastAPI; since then I built a FastAPI service.", [], 100.0, 100.0, True),
        ("I have no experience with FastAPI. Built a FastAPI project last year.", [], 50.0, 82.5, False),
        ("Built a FastAPI project last year. I have no experience with FastAPI.", [], 50.0, 82.5, False),
        ("", ["FastAPI"], 100.0, 100.0, True),
        ("No experience with FastAPI.", ["FastAPI"], 50.0, 82.5, False),
        ("Built a Django service for internal document search.", [], 75.0, 91.25, False),
        ("Currently learning Django.", [], 50.0, 82.5, False),
    ],
)
def test_synthetic_evidence_matrix(body, declared, exp_skills, exp_overall, exp_fastapi_matched):
    res, _ = _eval(body, declared)
    assert res["skills_score"] == pytest.approx(exp_skills, abs=0.1)
    assert res["overall_score"] == pytest.approx(exp_overall, abs=0.1)

    fastapi_row = next(s for s in res["evaluated_skills"] if s["name"] == "FastAPI")
    matched = fastapi_row["status"] == EvaluatedSkillStatus.MATCHED
    assert matched is exp_fastapi_matched


def test_required_vs_preferred_behavior():
    # When FastAPI is preferred (not required)
    res_absent, _ = _eval("", [], fastapi_required=False)
    assert res_absent["skills_score"] == pytest.approx(80.0, abs=0.1)
    assert res_absent["overall_score"] == pytest.approx(93.0, abs=0.1)

    res_denied, _ = _eval("No experience with FastAPI.", [], fastapi_required=False)
    assert res_denied["skills_score"] == pytest.approx(80.0, abs=0.1)
    assert res_denied["overall_score"] == pytest.approx(93.0, abs=0.1)

    res_demo, _ = _eval("Built a FastAPI service for internal document search.", [], fastapi_required=False)
    assert res_demo["skills_score"] == pytest.approx(100.0, abs=0.1)
    assert res_demo["overall_score"] == pytest.approx(100.0, abs=0.1)


def test_span_fidelity_and_provenance():
    # Demonstration provenance
    res_demo, text_demo = _eval("Built a FastAPI service for internal document search.", [])
    fastapi_claim = next(c for c in res_demo["evidence_claims"] if c.get("requirement") == "FastAPI")
    assert fastapi_claim["source_snippet"] is not None
    assert fastapi_claim["character_start"] is not None
    assert fastapi_claim["character_end"] is not None
    # Token exact slice check
    slice_token = text_demo[fastapi_claim["character_start"]:fastapi_claim["character_end"]]
    assert slice_token == "FastAPI"

    # Declared provenance
    res_decl, _ = _eval("", ["FastAPI"])
    fastapi_decl_claim = next(c for c in res_decl["evidence_claims"] if c.get("requirement") == "FastAPI")
    assert fastapi_decl_claim["source_section"] == "candidate_profile"
    assert fastapi_decl_claim["character_start"] is None
    assert fastapi_decl_claim["character_end"] is None
    assert "Candidate declared FastAPI" in fastapi_decl_claim["claim_text"]


def test_acronym_disambiguation_section_boundary():
    # Context should not leak across double newlines
    text_leaked = "Selected Coursework in Physics.\nAP Physics C Mechanics.\n\nAccounting Department\nManaged daily invoice reconciliation."
    evidence = taxonomy.extract_skill_evidence_from_text(text_leaked)
    names = [s["canonical_name"] for s in evidence["supported"]]
    assert "Accounts Payable" not in names

    # Legitimate AP in accounting section
    text_valid = "Accounting Operations\nManaged AP and invoice reconciliation for client vendors."
    evidence_valid = taxonomy.extract_skill_evidence_from_text(text_valid)
    names_valid = [s["canonical_name"] for s in evidence_valid["supported"]]
    assert "Accounts Payable" in names_valid


def test_newly_curated_skills():
    # Airflow, Kafka, and Machine Learning
    text = (
        "Data Engineer\n"
        "Maintained Airflow DAGs for ETL jobs.\n"
        "Operated Kafka clusters for event streaming.\n"
        "Developed Machine Learning models for demand prediction."
    )
    ev = taxonomy.extract_skill_evidence_from_text(text)
    supp = {s["canonical_name"] for s in ev["supported"]}
    assert "Airflow" in supp
    assert "Kafka" in supp
    assert "Machine Learning" in supp


def test_adversarial_regex_performance():
    # Ensure all updated regexes have bounded linear time (Alert #17 compliance)
    adversarial_text = "the team of engineers with great passion and " * 5000 + "!"
    patterns = [
        _HISTORICAL_NEGATION_RE,
        _LATER_POSITIVE_RE,
        _LEARNING_ONLY_RE,
        _THIRD_PARTY_RE,
        _QUOTED_REQUIREMENT_RE,
    ]
    for pat in patterns:
        t0 = time.perf_counter()
        pat.search(adversarial_text)
        elapsed = time.perf_counter() - t0
        assert elapsed < 0.05, f"Pattern {pat.pattern[:30]} exceeded 50ms ({elapsed*1000:.1f}ms)"
