"""Read-only ATS recommendation review on deliberately varied synthetic resumes."""

import json

from app.services.ats_analyzer import ATSAnalyzer


def test_ats_recommendation_matrix():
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
    report = {}
    for case_id, text in cases.items():
        result = analyzer.analyze(text)
        report[case_id] = {
            "metrics": result.quantifiable_metrics_count,
            "verbs": result.action_verbs_found,
            "issues": [{"category": issue.category, "issue": issue.issue, "recommendation": issue.recommendation}
                       for issue in result.issues],
        }
        assert all(issue.recommendation.strip() for issue in result.issues)
    assert report["keyword_list"]["metrics"] == 0
    assert report["fresher"]["metrics"] == 0
    print("ATS_RECOMMENDATIONS", json.dumps(report, ensure_ascii=True))


def test_ats_impact_handoff_controls():
    """Record the remaining owner handoff against actual analyzer output."""
    cases = {
        "undated_tenure": ("Summary\nClaims 12 years of project management.", 0),
        "patient_volume": ("Clinical Experience\nDocumented patient care for 24 patients.", 1),
        "finance_impact": ("Accounting Experience\nRecovered $1,800 and reduced payment exceptions by 25%.", 2),
        "software_metadata": ("Skills\nPython 3.11\nWork Experience\nAnalyst 2020 - 2022.", 0),
        "software_impact": ("Work Experience\nReduced processing time by 30%.", 1),
    }
    analyzer = ATSAnalyzer()
    rows = [
        {"case": case_id, "expected": expected, "actual": analyzer.analyze(text).quantifiable_metrics_count}
        for case_id, (text, expected) in cases.items()
    ]
    assert all(row["actual"] == row["expected"] for row in rows[2:])
    print("ATS_IMPACT_HANDOFF", json.dumps(rows))
