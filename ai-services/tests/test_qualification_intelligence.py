"""AI26–AI30 regressions on source precision, qualification evidence, and feedback."""

from datetime import date, datetime

import pytest

from src.extractors import education_extractor
from src.extractors.education_extractor import EducationExtractor
from src.extractors.experience_extractor import ExperienceExtractor
from src.similarity.evidence import evaluate_skill_evidence


def test_projects_breaks_future_roles_and_invalid_months_do_not_add_tenure():
    future = datetime.now().year + 2
    result = ExperienceExtractor().extract(
        f"""Work Experience
- Freelance Analyst | Clients | Jan 2020 - Jan 2022
- Used Python from Jan 2021 to Jan 2022.
Contract Analyst | Agency | Jan 2021 - Jan 2023
Career break | Jan 2023 - Jan 2024
Research Intern | School | Jan 2024 - Jul 2024
Consultant | Lab | Jan 2025 - Jun 2025
Typo Analyst | Client | 13/2015 - Jan 2016
Future Analyst | Lab | Jan {future} - Present
Academic Projects: Internship study
Coordinator | College | Jan 2018 - Dec 2019
Professional Projects
Prototype | College | Jan 2015 - Dec 2016"""
    )
    assert [row["role_title"] for row in result["entries"]] == [
        "Freelance Analyst", "Contract Analyst", "Research Intern", "Consultant",
    ]
    assert result["entries"][0]["highlights"] == ["Used Python from Jan 2021 to Jan 2022."]
    assert result["entries"][2]["is_internship"]
    assert result["total_experience_months"] == 41


def test_date_only_ranges_and_undated_seniority_do_not_create_roles():
    assert ExperienceExtractor().extract("Jan 2018 - Jan 2025")["entries"] == []
    assert ExperienceExtractor().extract("Senior Analyst with 10 years in operations")["entries"] == []


def test_degree_award_year_and_specialization_are_scoped_to_the_record():
    rows = EducationExtractor().degrees(
        "M.Sc. in Accounting | Crown University (2019 - 2021)\n"
        "BSc in Nursing\n  Coast University\n  Expected 2029\n"
        "Bachelor of Accountancy | Town University | 2019\n"
        "Focused on reporting at the institute in 2020"
    )
    assert [(row["degree_level"], row["field_of_study"], row["graduation_year"], row["status"]) for row in rows] == [
        ("Master", "Accounting", 2021, "reported"),
        ("Bachelor", "Nursing", None, "in_progress"),
        ("Bachelor", "Accounting", 2019, "reported"),
    ]
    assert rows[1]["source_text"] == "BSc in Nursing\n  Coast University\n  Expected 2029"
    assert EducationExtractor().extract("BA in Accounting | Enrolled 2020") == []


@pytest.mark.parametrize(("separator", "text"), [
    (education_extractor._DEGREE_PART_SEPARATOR, " \t—\t Coast University"),
    (education_extractor._DEGREE_LABEL_SEPARATOR, "\t (2021)"),
    (education_extractor._DEGREE_LABEL_SEPARATOR, "\t expected 2029"),
    (education_extractor._CERTIFICATION_NAME_SEPARATOR, " \t—\t issued by PMI"),
])
def test_qualification_separators_start_at_the_whitespace_boundary(separator, text):
    assert separator.match(text) is not None
    assert separator.match(text, pos=1) is None


def test_qualification_separators_preserve_resume_fields():
    extractor = EducationExtractor()
    [degree] = extractor.degrees("BSc in Nursing\t—\tCoast University\t (2018 – 2021)")
    assert (degree["degree_name"], degree["institution"], degree["graduation_year"]) == (
        "BSc in Nursing", "Coast University", 2021,
    )

    [pending] = extractor.degrees("MSc in Accounting\t expected 2029")
    assert (pending["degree_name"], pending["status"], pending["graduation_year"]) == (
        "MSc in Accounting", "in_progress", None,
    )

    [credential] = extractor.certifications("PMP\t—\tissued by PMI | expired 2022")
    assert (credential["name"], credential["issuer"], credential["status"]) == ("PMP", "PMI", "expired")


@pytest.mark.parametrize(("requirement", "status", "reason"), [
    ("Python OR Java", "supported", "compound_or"),
    ("Python AND Java", "not_detected", "compound_and"),
    ("Python AND Java OR Docker", "insufficient_information", "ambiguous_requirement"),
    ("Python AND WidgetOps", "insufficient_information", "ambiguous_requirement"),
    ("Bachelor's degree in Computer Science or equivalent experience", "insufficient_information", "ambiguous_requirement"),
    ("Bachelor's degree in Computer Science", "supported", "reported_degree"),
    ("Master's degree in Accounting", "insufficient_information", "degree_unverified"),
    ("Active PMP", "insufficient_information", "certification_unverified"),
    ("Cisco Certified Network Associate", "supported", "reported_certification"),
    ("Kubernetes", "not_detected", "unmentioned"),
    ("3 years of experience", "insufficient_information", "ambiguous_requirement"),
])
def test_requirement_evidence_respects_explicit_conditions(requirement, status, reason):
    profile = {"sections": {
        "experience": "No experience with Java.\nUsed Python for data pipelines. Operated AWS ECS. Used Python and WidgetOps to run forecasts.",
        "education": "BSc in CS | State University | 2018\nPursuing MSc in Accounting | Lakes University",
        "certifications": "PMP | issued by PMI | expired 2022\nCCNA | issued by Cisco\nPMP (prep course)",
    }}
    [row] = evaluate_skill_evidence(profile, {"required_skills": [requirement]})["evidence_breakdown"]
    assert (row["status"], row["verification_type"]) == (status, reason)
    assert not row["is_confirmed_gap"]
    if reason == "compound_or":
        assert [item["status"] for item in row["components"]] == ["supported", "not_detected"]
    if requirement == "Active PMP":
        assert row["issuer"] == "PMI" and row["credential_status"] == "expired"
        assert "renewal" in row["note"]


def test_skill_duration_uses_dated_direct_use_and_merges_overlap():
    profile = {"skills": ["Python"], "sections": {
        "experience": "Analyst at Lab | Jan 2016 - Jan 2023\n"
        "- Used Python from Jan 2020 to Jan 2022.\n"
        "- Worked with Python from Jan 2021 to Jan 2023.\n"
        "- The vendor used Python from Jan 2016 to Jan 2020.\n"
        "- Used Java from Jan 2016 to Jan 2023.",
        "projects": "Used Python from Jan 2016 to Jan 2020.",
    }}
    lower, higher = evaluate_skill_evidence(
        profile, {"required_skills": ["3+ years of Python", "Python (4 years)"]},
    )["evidence_breakdown"]
    assert (lower["status"], lower["documented_months"], len(lower["supporting_quotes"])) == ("supported", 36, 2)
    assert higher["status"] == "insufficient_information"
    assert higher["minimum_months"] == 48


def test_skill_duration_without_dated_use_does_not_borrow_role_tenure():
    [row] = evaluate_skill_evidence(
        {"sections": {"experience": "Analyst at Lab | Jan 2010 - Jan 2025\nUsed Python.\n5 years of Python."}},
        {"required_skills": ["Python (3 years)"]},
    )["evidence_breakdown"]
    assert row["status"] == "insufficient_information"
    assert "documented_months" not in row


def test_feedback_deduplicates_aliases_and_cites_the_actual_declaration():
    report = evaluate_skill_evidence(
        {"skills": ["K8s"], "sections": {"experience": "Maintained service documentation across multiple teams."}},
        {"required_skills": ["Kubernetes", "Terraform"], "preferred_skills": ["K8s", "Terraform", "Docker"]},
    )
    required, _, optional = report["evidence_breakdown"]
    assert required["evidence_quote"] == "Declared skill item: 'K8s'"
    assert optional["category"] == "preferred"
    assert report["missing_or_gap_concepts"] == ["Terraform", "Docker"]


def test_named_tool_requirements_keep_platform_and_language_claims_distinct():
    profile = {"skills": ["AWS", "Amazon S3"], "sections": {
        "experience": "Built an ASP.NET application. Used lambda expressions in Python.",
    }}
    rows = evaluate_skill_evidence(profile, {"required_skills": [
        "AWS", "S3", "EC2", "AWS Lambda", "C#", ".NET",
    ]})["evidence_breakdown"]
    assert [row["status"] for row in rows] == [
        "supported", "supported", "not_detected", "not_detected", "not_detected", "supported",
    ]
    assert rows[1]["evidence_quote"] == "Declared skill item: 'Amazon S3'"


def test_entity_endpoint_preserves_explicit_qualification_state(client):
    response = client.post("/api/v1/ai/extract-entities", json={"text":
        "Summary\nAnalyst at Somewhere | 2015 - 2024\n"
        "Education\nPursuing MSc in IT | State University | expected 2029\n"
        "Certifications\nPMP (prep course)\nCCNA | issued by Cisco | expired 2022"
    })
    assert response.status_code == 200
    data = response.json()
    assert data["entities"]["experience"] == []
    assert data["entities"]["education"] == []
    qualifications = data["extraction_metadata"]["qualifications"]
    assert qualifications["degrees"][0]["status"] == "in_progress"
    assert [row["status"] for row in qualifications["credentials"]] == ["course_listed", "expired"]


def test_matching_endpoint_carries_component_evidence_in_the_existing_breakdown(client):
    response = client.post("/api/v1/ai/semantic-match", json={
        "candidate_profile": {"skills": ["Python"]},
        "job_requisition": {"title": "Analyst", "required_skills": ["Python OR Java"]},
        "method": "baseline",
    })
    assert response.status_code == 200
    [row] = response.json()["evidence_breakdown"]
    assert row["status"] == "supported"
    assert row["components"][0]["requirement"] == "Python"


def test_worker_payload_returns_highest_reported_degree_first(client):
    response = client.post("/api/v1/ai/extract-entities", json={
        "text": "BA in Accounting\nMSc in Finance\nDoctorate (ongoing)",
        "sections": {"education": "BA in Accounting\nMSc in Finance\nDoctorate (ongoing)"},
    })
    assert response.status_code == 200
    data = response.json()
    assert [row["degree_level"] for row in data["entities"]["education"]] == ["Master", "Bachelor"]
    assert [row["status"] for row in data["extraction_metadata"]["qualifications"]["degrees"]] == [
        "reported", "reported", "in_progress",
    ]


@pytest.mark.parametrize(("label", "kind", "status"), [
    ("Active PMP | expires 2026-09-14", "expired", "insufficient_information"),
    ("PMP | expires 2026-09-15", "current", "supported"),
    ("Active PMP | expires 2027-00", "validity_uncertain", "insufficient_information"),
    ("Active PMP | expires next year", "validity_uncertain", "insufficient_information"),
    ("PMP | not certified", "in_progress", "insufficient_information"),
])
def test_certification_expiry_and_completion_uncertainty(monkeypatch, label, kind, status):
    class FixedDate(date):
        @classmethod
        def today(cls):
            return cls(2026, 9, 15)

    monkeypatch.setattr(education_extractor, "date", FixedDate)
    [row] = evaluate_skill_evidence(
        {"sections": {"certifications": label}}, {"required_skills": ["Active PMP"]},
    )["evidence_breakdown"]
    assert (row["credential_status"], row["status"]) == (kind, status)


def test_unfamiliar_credential_claim_requires_confirmation():
    [row] = evaluate_skill_evidence(
        {"sections": {"certifications": "Certified Widget Specialist | issued by Widget Guild"}},
        {"required_skills": ["Certified Widget Specialist"]},
    )["evidence_breakdown"]
    assert (row["status"], row["verification_type"]) == ("insufficient_information", "certification_unverified")
    assert row["evidence_quote"] == "Certified Widget Specialist | issued by Widget Guild"


def test_dated_skill_use_requires_local_disambiguation():
    def result(experience):
        [row] = evaluate_skill_evidence(
            {"sections": {"experience": experience}}, {"required_skills": ["R (3 years)"]},
        )["evidence_breakdown"]
        return row

    assert result("Used R from Jan 2020 to Jan 2024.")["status"] == "insufficient_information"
    qualified = result("Used R programming from Jan 2020 to Jan 2024.")
    assert (qualified["status"], qualified["documented_months"]) == ("supported", 48)
