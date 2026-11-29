from __future__ import annotations

from app.services.ats_analyzer import ATSAnalyzer, ats_analyzer


def test_undated_year_claim_not_counted_as_impact_metric():
    """Verify that an undated 12-year experience claim is excluded from quantifiable impact metrics."""
    text = "Summary\nClaims 12 years of project management. No experience with risk management."
    result = ats_analyzer.analyze(text)
    assert result.quantifiable_metrics_count == 0


def test_clinical_patient_count_recognized_as_metric():
    """Verify that explicit patient counts are recognized as legitimate measurable accomplishments."""
    text = "Clinical Experience\nDocumented patient care for 24 patients. Maintained electronic health records."
    result = ats_analyzer.analyze(text)
    assert result.quantifiable_metrics_count == 1
    assert "documented" in result.action_verbs_found
    assert "maintained" in result.action_verbs_found
    assert result.detected_sections["experience"] is True


def test_fresher_coursework_heading_and_verb_isolation():
    """
    Verify:
    1. 'Selected Coursework' is recognized under Education.
    2. Heading words (e.g. 'Selected') are not falsely classified as candidate action verbs.
    3. Coursework and project descriptions produce 0 false metric counts.
    """
    text = "Selected Coursework\nBSc Statistics\nAcademic Projects\nBuilt a classifier using PyTorch."
    result = ats_analyzer.analyze(text)
    assert result.detected_sections["education"] is True
    assert result.detected_sections["projects"] is True
    assert "selected" not in result.action_verbs_found
    assert "built" in result.action_verbs_found
    assert result.quantifiable_metrics_count == 0


def test_campaign_experience_heading_recognized():
    """Verify 'Campaign Experience' is recognized as an experience section header alias."""
    text = "Campaign Experience\nManaged email campaigns and developed content strategy."
    result = ats_analyzer.analyze(text)
    assert result.detected_sections["experience"] is True
    assert "managed" in result.action_verbs_found
    assert "developed" in result.action_verbs_found


def test_codex_ats_recommendation_benchmark_matrix_cases():
    """Verify the 7 synthetic benchmark cases from Codex benchmark read-only suite."""
    cases = {
        "fresher": "Selected Coursework\nBSc Statistics\nAcademic Projects\nBuilt a classifier using PyTorch.",
        "unheaded_finance": "Reconciled supplier invoices and documented the general ledger.",
        "clinical": "Clinical Experience\nDocumented patient care for 24 patients. Maintained electronic health records.",
        "career_transition": "Work Experience\nManaged vendor schedules.\nProjects\nBuilt a Power BI report.",
        "keyword_list": "Skills\nPython, Kubernetes, Python, Kubernetes, Python, Kubernetes",
        "unsupported_metric": "Summary\nClaims 12 years of project management. No experience with risk management.",
        "short_marketing": "Campaign Experience\nManaged email campaigns and developed content strategy.",
    }
    analyzer = ATSAnalyzer()
    reports = {}
    for case_id, text in cases.items():
        res = analyzer.analyze(text)
        reports[case_id] = res
        assert all(issue.recommendation.strip() for issue in res.issues)

    # Keyword list should have 0 metrics and 0 verbs
    assert reports["keyword_list"].quantifiable_metrics_count == 0
    assert len(reports["keyword_list"].action_verbs_found) == 0

    # Fresher should have 0 metrics and exclude "selected" from verbs
    assert reports["fresher"].quantifiable_metrics_count == 0
    assert "selected" not in reports["fresher"].action_verbs_found
    assert "built" in reports["fresher"].action_verbs_found

    # Clinical should have exactly 1 metric ("24 patients")
    assert reports["clinical"].quantifiable_metrics_count == 1

    # Unsupported metric should have 0 metrics (excluding "12 years")
    assert reports["unsupported_metric"].quantifiable_metrics_count == 0

    # Short marketing should recognize experience and extract verbs
    assert reports["short_marketing"].detected_sections["experience"] is True
    assert "managed" in reports["short_marketing"].action_verbs_found
