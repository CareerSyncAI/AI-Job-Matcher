from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

from app.models.enums import EvaluatedSkillStatus
from app.services.evaluation import DeterministicEvaluationEngine
from app.services.scoring import EvaluatedRequirement, Weights, required_coverage_tier
from app.services.taxonomy import _THIRD_PARTY_RE, taxonomy


def test_cross_runtime_direct_evidence_alignment_46_comparisons():
    """Verify backend evaluation engine achieves 46/46 direct evidence agreement against the cross-domain benchmark."""
    fixture_file = Path(__file__).parent / "fixtures" / "cross_domain_challenge_d09a0c6.json"
    if fixture_file.exists():
        raw_fixture = fixture_file.read_text(encoding="utf-8")
    else:
        repo_fixture = Path(__file__).resolve().parents[2] / "ai-services" / "fixtures" / "evaluation" / "cross_domain_challenge.json"
        if repo_fixture.exists():
            raw_fixture = repo_fixture.read_text(encoding="utf-8")
        else:
            raw_fixture = subprocess.check_output(
                ["git", "show", "d09a0c6:ai-services/fixtures/evaluation/cross_domain_challenge.json"],
            ).decode("utf-8")
    groups = json.loads(raw_fixture)["groups"]
    backend = DeterministicEvaluationEngine()
    weights = Weights(35, 35, 15, 15)

    total_rows = 0
    correct_rows = 0
    disagreements = []
    ranking = {"correct": 0, "tied": 0, "reversed": 0}

    for group in groups:
        requisition = group["job_requisition"]
        skills = [
            SimpleNamespace(name=skill, required=category == "required")
            for category in ("required", "preferred")
            for skill in requisition[f"{category}_skills"]
        ]
        job = SimpleNamespace(
            title=requisition["title"],
            description=requisition["description"],
            skills=skills,
            experience_min_years=0,
            education_required="Any",
        )
        scores = {}
        for case in group["cases"]:
            profile = case["candidate_profile"]
            declared = profile.get("skills", [])
            candidate = SimpleNamespace(
                name="",
                headline=profile.get("headline", ""),
                total_experience_years=None,
                education={"skills": declared},
            )
            text = "\n".join(
                filter(
                    None,
                    (
                        profile.get("headline"),
                        profile.get("experience_summary"),
                        *profile.get("sections", {}).values(),
                    ),
                )
            )
            resume = SimpleNamespace(extracted_text=text) if text else None
            actual = backend.evaluate(job=job, candidate=candidate, resume=resume, weights=weights)
            backend_status = {row["name"]: row["status"] for row in actual["evaluated_skills"]}
            expected = case["expected_evidence"]

            for skill, label in expected.items():
                total_rows += 1
                want = label == "supported"
                backend_direct = backend_status[skill] == EvaluatedSkillStatus.MATCHED
                if backend_direct == want:
                    correct_rows += 1
                else:
                    disagreements.append(
                        {
                            "case": case["id"],
                            "skill": skill,
                            "expected": label,
                            "backend": backend_status[skill].value,
                        }
                    )

            tier = required_coverage_tier(
                EvaluatedRequirement(required=skill.required, status=backend_status[skill.name])
                for skill in skills
            )
            scores[case["id"]] = (-tier, actual["overall_score"])

        for higher, lower, _ in group["qualification_order"]:
            high, low = scores[higher], scores[lower]
            ranking["correct" if high > low else "tied" if high == low else "reversed"] += 1

    assert total_rows == 46
    assert correct_rows == 46
    assert len(disagreements) == 0
    assert ranking["correct"] == 8
    assert ranking["tied"] == 0
    assert ranking["reversed"] == 0


def test_academic_ap_physics_disambiguation():
    """Verify academic AP courses are distinguished from Accounts Payable."""
    academic_text = "Built AP Physics demonstrations for students. Maintained the general ledger for a student club."
    ev_academic = taxonomy.extract_skill_evidence_from_text(academic_text)
    academic_skills = {item["canonical_name"] for item in ev_academic["supported"]}
    assert "Accounts Payable" not in academic_skills
    assert "General Ledger" in academic_skills

    genuine_ap = "Managed AP invoices and processed accounts payable in corporate accounting."
    ev_genuine = taxonomy.extract_skill_evidence_from_text(genuine_ap)
    genuine_skills = {item["canonical_name"] for item in ev_genuine["supported"]}
    assert "Accounts Payable" in genuine_skills


def test_bare_keyword_list_and_keyword_stuffing():
    """Verify pipe-delimited keyword stuffing is classified as unsupported."""
    stuffing = "Electronic health records | EHR | EHR | Vital signs monitoring | Vital signs monitoring | Patient care."
    ev_stuffing = taxonomy.extract_skill_evidence_from_text(stuffing)
    assert len(ev_stuffing["supported"]) == 0
    assert len(ev_stuffing["unsupported"]) >= 1
    unsupported_reasons = {item["unsupported_reason"] for item in ev_stuffing["unsupported"]}
    assert "keyword_stuffing" in unsupported_reasons

    demonstrated = "Used an EHR for ward documentation. Managed vital signs monitoring and delivered direct patient care."
    ev_demonstrated = taxonomy.extract_skill_evidence_from_text(demonstrated)
    demonstrated_skills = {item["canonical_name"] for item in ev_demonstrated["supported"]}
    assert {"Electronic Health Records", "Vital Signs Monitoring", "Patient Care"} <= demonstrated_skills


def test_alert_17_bounded_adversarial_recheck():
    """Recheck CodeQL alert #17 polynomial regex safety with a bounded adversarial string."""
    adversarial = "worked with" + (" " * 40000) + "team"
    start_time = time.perf_counter()
    match = _THIRD_PARTY_RE.search(adversarial)
    elapsed = time.perf_counter() - start_time
    assert match is not None
    # Must complete in under 0.05 seconds on 40,000 spaces
    assert elapsed < 0.05
