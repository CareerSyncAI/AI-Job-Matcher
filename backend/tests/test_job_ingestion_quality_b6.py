from __future__ import annotations

# ruff: noqa: E402
import sys
from pathlib import Path

import pytest

pytest.importorskip("pandas")

# Ensure scripts/data_ingestion is on path
ingestion_dir = str(Path(__file__).resolve().parents[2] / "scripts" / "data_ingestion")
if ingestion_dir not in sys.path:
    sys.path.insert(0, ingestion_dir)

from deduplicate import extract_seniority_tier, normalize_title_preserving_seniority
from normalize import clean_html_text, clean_job_url, extract_experience_requirement


def test_clean_job_url_valid_and_malformed():
    """Verify clean_job_url properly standardizes URLs and filters out invalid ones."""
    assert clean_job_url("https://example.com/jobs/123?utm_source=linkedin") == "https://example.com/jobs/123"
    assert clean_job_url("http://careers.company.com/apply/456") == "http://careers.company.com/apply/456"
    assert clean_job_url("company.com/jobs/789") == "https://company.com/jobs/789"
    assert clean_job_url("nan") == ""
    assert clean_job_url("none") == ""
    assert clean_job_url("") == ""
    assert clean_job_url("invalid_without_dot") == ""


def test_extract_experience_requirement():
    """Verify experience requirement parsing from natural text."""
    t1 = "We are seeking a Backend Engineer with 5+ years of experience in Python and PostgreSQL."
    assert "5+ years of experience" in extract_experience_requirement(t1)

    t2 = "Candidates should have 3-5 yrs experience in enterprise applications."
    assert "3-5 yrs experience" in extract_experience_requirement(t2)

    t3 = "Entry level position for new college graduates."
    assert extract_experience_requirement(t3) == ""


def test_clean_html_text_whitespace_normalization():
    """Verify HTML stripping, entity decoding, and non-breaking space normalization."""
    html_sample = "<p>Senior Software Engineer&nbsp;wanted.</p><br/><div>Must know <b>Python</b>.</div>"
    cleaned = clean_html_text(html_sample)
    assert "<" not in cleaned
    assert "&nbsp;" not in cleaned
    assert "Senior Software Engineer wanted.\n\nMust know Python." == cleaned


def test_seniority_tier_preservation():
    """Verify senior and junior roles never produce matching titles or seniority tiers."""
    sr_title = "Senior Software Engineer"
    jr_title = "Junior Software Engineer"
    lead_title = "Staff Software Engineer"

    assert extract_seniority_tier(sr_title) == "senior"
    assert extract_seniority_tier(jr_title) == "junior"
    assert extract_seniority_tier(lead_title) == "lead_staff"

    assert normalize_title_preserving_seniority(sr_title) != normalize_title_preserving_seniority(jr_title)
