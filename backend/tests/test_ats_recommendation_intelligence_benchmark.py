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
