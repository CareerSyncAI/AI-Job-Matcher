"""Measure direct-evidence agreement on shared synthetic profiles and requisitions."""

from __future__ import annotations

import json
from collections import Counter
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models.enums import EvaluatedSkillStatus
from app.services.evaluation import DeterministicEvaluationEngine
from app.services.scoring import EvaluatedRequirement, Weights, required_coverage_tier


@pytest.mark.parametrize("fixture_name", ["cross_domain_challenge.json", "independent_resume_challenge.json"])
def test_cross_runtime_direct_evidence_benchmark(monkeypatch, fixture_name):
    service = Path(__file__).resolve().parents[2] / "ai-services"
    monkeypatch.syspath_prepend(str(service))
    evaluate_ai_evidence = import_module("src.similarity.evidence").evaluate_skill_evidence
    fixture = service / "fixtures" / "evaluation" / fixture_name
    groups = json.loads(fixture.read_text(encoding="utf-8"))["groups"]
    backend = DeterministicEvaluationEngine()
    weights = Weights(35, 35, 15, 15)
    counts: Counter[str] = Counter()
    ranking: Counter[str] = Counter()
    disagreements = []
    for group in groups:
        requisition = group["job_requisition"]
        skills = [
            SimpleNamespace(name=skill, required=category == "required")
            for category in ("required", "preferred")
            for skill in requisition[f"{category}_skills"]
        ]
        job = SimpleNamespace(
            title=requisition["title"], description=requisition["description"],
            skills=skills, experience_min_years=0, education_required="Any",
        )
        scores = {}
        for case in group["cases"]:
            profile = case["candidate_profile"]
            declared = profile.get("skills", [])
            candidate = SimpleNamespace(
                name="", headline=profile.get("headline", ""),
                total_experience_years=None, education={"skills": declared},
            )
            # Supply the same facts in the representation each runtime consumes.
            text = "\n".join(filter(None, (
                profile.get("headline"), profile.get("experience_summary"), *profile.get("sections", {}).values(),
            )))
            resume = SimpleNamespace(extracted_text=text) if text else None
            actual = backend.evaluate(job=job, candidate=candidate, resume=resume, weights=weights)
            backend_status = {row["name"]: row["status"] for row in actual["evaluated_skills"]}
            ai_rows = {
                row["requirement"]: row
                for row in evaluate_ai_evidence(profile, requisition)["evidence_breakdown"]
            }
            expected = case["expected_evidence"]
            assert backend_status.keys() == ai_rows.keys() == expected.keys()
            for skill, label in expected.items():
                # Collapse only the direct-credit decision. Backend transfer and
                # explicit gaps have separate meanings in its authoritative score.
                want = label == "supported"
                backend_direct = backend_status[skill] == EvaluatedSkillStatus.MATCHED
                ai_row = ai_rows[skill]
                ai_direct = ai_row["status"] == "supported"
                counts["ai_declared_only"] += int(ai_row["verification_type"] == "declared_skill_token")
                counts["rows"] += 1
                for name, direct in (("backend", backend_direct), ("ai", ai_direct)):
                    counts[f"{name}_correct"] += int(direct == want)
                    counts[f"{name}_false_positives"] += int(direct and not want)
                if backend_direct != ai_direct:
                    disagreements.append({
                        "case": case["id"], "skill": skill, "expected": label,
                        "backend": backend_status[skill].value, "ai": ai_row["status"],
                        "ai_verification": ai_row["verification_type"],
                    })
                if case["id"] in {"bi-direct", "risk-sparse"}:
                    assert backend_direct == ai_direct == want

            tier = required_coverage_tier(
                EvaluatedRequirement(required=skill.required, status=backend_status[skill.name])
                for skill in skills
            )
            scores[case["id"]] = (-tier, actual["overall_score"])
        for higher, lower, _ in group["qualification_order"]:
            high, low = scores[higher], scores[lower]
            ranking["correct" if high > low else "tied" if high == low else "reversed"] += 1

    assert counts["rows"] > 0
    assert sum(ranking.values()) == sum(len(group["qualification_order"]) for group in groups)
    print("CROSS_RUNTIME", json.dumps({
        "fixture": fixture_name,
        **counts,
        "direct_agreements": counts["rows"] - len(disagreements),
        "disagreements": disagreements,
        "backend_qualification_pairs": ranking,
    }, sort_keys=True))
