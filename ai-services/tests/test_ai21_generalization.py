"""Regression coverage for the AI21 annotations and AI22 context rules."""

import pytest

from benchmarks.run_ai21 import evaluate
from src.extractors.skill_extractor import SkillExtractor
from src.similarity.evidence import classify_skill_evidence


def test_cross_domain_evidence_and_extraction():
    report = evaluate(lexical_only=True)
    assert report["profiles"] == 15
    assert report["evidence_errors"] == {}
    assert report["extraction_errors"] == []


def test_ambiguity_uses_local_prose_or_an_explicit_skills_item():
    extracted = SkillExtractor().extract_from_sections({
        "summary": "Balanced airflow and checked ventilation. Modernized orchestration at another employer.",
        "experience": "Inspected a new server node. Developed JavaScript applications.",
        "skills": "• Airflow | Python",
    })
    detected = {row["canonical_name"]: row["source_section"] for row in extracted}
    assert detected["Apache Airflow"] == "skills"
    assert "Node.js" not in detected


@pytest.mark.parametrize(("text", "expected"), [
    ("The successor could configure Prometheus next year.", "prospective_use"),
    ("Planned to configure Prometheus, but operated Prometheus during an outage.", "demonstrated_context"),
    ("Deployed a service and coordinated the Prometheus rollout.", "demonstrated_context"),
])
def test_prospective_claim_does_not_override_separate_demonstration(text, expected):
    status, quote, reason, _ = classify_skill_evidence("Prometheus", [], text)
    assert reason == expected
    assert status == ("supported" if expected == "demonstrated_context" else "insufficient_information")
    assert quote in text
    assert "Prometheus" in quote


def test_long_evidence_quote_contains_exact_mention():
    text = "In prior roles " + "worked across many regional sites " * 10 + "then deployed Prometheus in production."
    status, quote, _, _ = classify_skill_evidence("Prometheus", [], text)
    assert status == "supported"
    assert quote in text
    assert "deployed Prometheus" in quote
    assert len(quote) <= 200
