"""Measure direct-evidence agreement on shared synthetic profiles and requisitions."""

from __future__ import annotations

import json
from collections import Counter
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.models.enums import EvaluatedSkillStatus
from app.services.ats_analyzer import ATSAnalyzer
from app.services.evaluation import DeterministicEvaluationEngine
from app.services.experience_extractor import ExperienceExtractor
from app.services.scoring import EvaluatedRequirement, Weights, required_coverage_tier


@pytest.mark.parametrize(("suite", "fixtures"), [
    ("original", ("challenge_benchmark.json",)),
    ("extension", ("cross_domain_challenge.json",)),
    ("expanded", ("challenge_benchmark.json", "cross_domain_challenge.json")),
    ("independent", ("independent_resume_challenge.json",)),
])
def test_cross_runtime_direct_evidence_benchmark(monkeypatch, suite, fixtures):
    service = Path(__file__).resolve().parents[2] / "ai-services"
    monkeypatch.syspath_prepend(str(service))
    evaluate_ai_evidence = import_module("src.similarity.evidence").evaluate_skill_evidence
    fixture_root = service / "fixtures" / "evaluation"
    groups = [group for name in fixtures
              for group in json.loads((fixture_root / name).read_text(encoding="utf-8"))["groups"]]
    backend = DeterministicEvaluationEngine()
    weights = Weights(35, 35, 15, 15)
    counts: Counter[str] = Counter()
    ranking: Counter[str] = Counter()
    disagreements = []
    shared_errors = []
    status_errors = []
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
                counts["ai_exact_statuses"] += int(ai_row["status"] == label)
                for name, direct in (("backend", backend_direct), ("ai", ai_direct)):
                    counts[f"{name}_correct"] += int(direct == want)
                    counts[f"{name}_false_positives"] += int(direct and not want)
                category = next("required" if skill_def.required else "preferred"
                                 for skill_def in skills if skill_def.name == skill)
                row = {
                    "case": case["id"], "skill": skill, "category": category, "expected": label,
                    "backend": backend_status[skill].value, "ai": ai_row["status"],
                    "ai_verification": ai_row["verification_type"],
                }
                if backend_direct != ai_direct:
                    disagreements.append(row)
                elif ai_direct != want:
                    shared_errors.append(row)
                if ai_row["status"] != label:
                    status_errors.append(row)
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
        "suite": suite,
        **counts,
        "direct_agreements": counts["rows"] - len(disagreements),
        "disagreements": disagreements,
        "shared_direct_credit_errors": shared_errors,
        "ai_status_errors": status_errors,
        "backend_qualification_pairs": ranking,
    }, sort_keys=True))


def test_cross_runtime_section_and_tenure_benchmark(monkeypatch):
    service = Path(__file__).resolve().parents[2] / "ai-services"
    monkeypatch.syspath_prepend(str(service))
    sections = import_module("src.parsers.section_detector").SectionDetector()
    ai_tenure = import_module("src.extractors.experience_extractor").ExperienceExtractor()
    fixture = service / "fixtures" / "evaluation" / "independent_resume_challenge.json"
    groups = json.loads(fixture.read_text(encoding="utf-8"))["groups"]
    backend_ats, backend_tenure = ATSAnalyzer(), ExperienceExtractor()
    counts: Counter[str] = Counter()
    differences = []
    for group in groups:
        for case in group["cases"]:
            text = case["resume_text"]
            expected_sections = case["candidate_profile"]["sections"].keys()
            expected_months = case["expected_months"]
            ai_sections, backend_sections = sections.split_sections(text), backend_ats.analyze(text).detected_sections
            ai_months = ai_tenure.extract(text)["total_experience_months"]
            backend_months = backend_tenure.extract(text)["total_experience_months"]
            counts["cases"] += 1
            for name, detected, months in (("ai", ai_sections, ai_months), ("backend", backend_sections, backend_months)):
                counts[f"{name}_section_matches"] += int(all(detected.get(section) for section in expected_sections))
                counts[f"{name}_tenure_matches"] += int(months == expected_months)
            if ai_months != backend_months or ai_months != expected_months:
                differences.append({"case": case["id"], "ai_months": ai_months,
                                    "backend_months": backend_months, "expected_months": expected_months})
    assert counts["cases"] == 36
    print("CROSS_RUNTIME_STRUCTURE", json.dumps({**counts, "tenure_differences": differences}, sort_keys=True))
