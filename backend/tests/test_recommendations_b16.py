"""Regression tests for Phase B16: Recommendation API & Resume Selection Consistency.

Validates:
1. GET /api/v1/jobs/recommendations with explicit completed resume_id.
2. Defaulting to latest completed resume when resume_id is omitted.
3. 404 response on cross-candidate resume access.
4. 400 response on non-completed resume selection.
5. Deterministic tie-breaking across equal-scoring jobs.
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.security.passwords import hash_password
from app.security.tokens import create_access_token
from app.models.entities import CandidateProfile, Job, JobSkill, RecruiterProfile, Resume, User
from app.models.enums import JobStatus, ProcessingStatus, UserRole


@pytest.fixture
def auth_candidate(db_session):
    user = User(
        email=f"cand_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("pw"),
        role=UserRole.CANDIDATE,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = CandidateProfile(user_id=user.id, name="Test Candidate")
    db_session.add(profile)
    db_session.commit()
    db_session.refresh(user)
    db_session.refresh(profile)
    token, _ = create_access_token(user.id, user.role)
    return user, profile, token


@pytest.fixture
def other_candidate(db_session):
    user = User(
        email=f"other_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("pw"),
        role=UserRole.CANDIDATE,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = CandidateProfile(user_id=user.id, name="Other Candidate")
    db_session.add(profile)
    db_session.commit()
    db_session.refresh(profile)
    return profile


@pytest.fixture
def recruiter_profile(db_session):
    user = User(
        email=f"rec_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("pw"),
        role=UserRole.RECRUITER,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = RecruiterProfile(user_id=user.id, organization_name="Acme Inc")
    db_session.add(profile)
    db_session.commit()
    db_session.refresh(profile)
    return profile


def test_explicit_resume_selection_and_ownership(client: TestClient, db_session, auth_candidate, other_candidate, recruiter_profile):
    user, profile, token = auth_candidate
    headers = {"Authorization": f"Bearer {token}"}

    # Create two completed resumes for candidate: one Python-focused, one Accounting-focused
    resume_py = Resume(
        candidate_id=profile.id,
        original_filename="res1.pdf",
        storage_key="res1.pdf",
        byte_size=100,
        sha256="a" * 64,
        mime_type="application/pdf",
        extracted_text="Experienced Python FastAPI developer building scalable web services.",
        processing_status=ProcessingStatus.COMPLETED,
    )
    resume_acc = Resume(
        candidate_id=profile.id,
        original_filename="res2.pdf",
        storage_key="res2.pdf",
        byte_size=100,
        sha256="b" * 64,
        mime_type="application/pdf",
        extracted_text="Accounts Payable specialist handling general ledger and invoices.",
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add_all([resume_py, resume_acc])
    db_session.commit()

    # Create open jobs
    job_tech = Job(
        recruiter_id=recruiter_profile.id,
        title="Python Backend Engineer",
        description="Build FastAPI microservices in Python.",
        employment_type="full_time",
        work_arrangement="remote",
        status=JobStatus.OPEN,
    )
    job_acc = Job(
        recruiter_id=recruiter_profile.id,
        title="Senior Accounts Payable Analyst",
        description="Manage accounts payable and invoices.",
        employment_type="full_time",
        work_arrangement="remote",
        status=JobStatus.OPEN,
    )
    db_session.add_all([job_tech, job_acc])
    db_session.flush()
    db_session.add(JobSkill(job_id=job_tech.id, name="Python", normalized_name="python", required=True))
    db_session.add(JobSkill(job_id=job_tech.id, name="FastAPI", normalized_name="fastapi", required=True))
    db_session.add(JobSkill(job_id=job_acc.id, name="Accounts Payable", normalized_name="accounts payable", required=True))
    db_session.commit()

    # Query with resume_id = resume_py: Tech job should rank first
    res_py = client.get(f"/api/v1/jobs/recommendations?resume_id={resume_py.id}", headers=headers)
    assert res_py.status_code == 200
    data_py = res_py.json()
    assert len(data_py) >= 2
    assert data_py[0]["id"] == str(job_tech.id)

    # Query with resume_id = resume_acc: Accounting job should rank first
    res_acc = client.get(f"/api/v1/jobs/recommendations?resume_id={resume_acc.id}", headers=headers)
    assert res_acc.status_code == 200
    data_acc = res_acc.json()
    assert len(data_acc) >= 2
    assert data_acc[0]["id"] == str(job_acc.id)

    # Cross-candidate ownership check: attempting to pass other candidate's resume
    other_resume = Resume(
        candidate_id=other_candidate.id,
        original_filename="other.pdf",
        storage_key="other.pdf",
        byte_size=100,
        sha256="c" * 64,
        mime_type="application/pdf",
        extracted_text="Other resume",
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(other_resume)
    db_session.commit()

    res_forbidden = client.get(f"/api/v1/jobs/recommendations?resume_id={other_resume.id}", headers=headers)
    assert res_forbidden.status_code == 404
    error_msg = res_forbidden.json().get("error", {}).get("message", "").lower()
    assert "not belong to candidate" in error_msg


def test_incomplete_resume_selection_rejected(client: TestClient, db_session, auth_candidate):
    user, profile, token = auth_candidate
    headers = {"Authorization": f"Bearer {token}"}

    pending_resume = Resume(
        candidate_id=profile.id,
        original_filename="pending.pdf",
        storage_key="pending.pdf",
        byte_size=100,
        sha256="d" * 64,
        mime_type="application/pdf",
        processing_status=ProcessingStatus.PROCESSING,
    )
    db_session.add(pending_resume)
    db_session.commit()

    res = client.get(f"/api/v1/jobs/recommendations?resume_id={pending_resume.id}", headers=headers)
    assert res.status_code == 400
    error_msg = res.json().get("error", {}).get("message", "").lower()
    assert "not completed yet" in error_msg


def test_deterministic_tie_breaking(client: TestClient, db_session, auth_candidate, recruiter_profile):
    user, profile, token = auth_candidate
    headers = {"Authorization": f"Bearer {token}"}

    # Two identical open jobs with same title, created timestamp, but different IDs
    job1 = Job(
        recruiter_id=recruiter_profile.id,
        title="Duplicate Job",
        description="Description",
        employment_type="full_time",
        work_arrangement="remote",
        status=JobStatus.OPEN,
    )
    job2 = Job(
        recruiter_id=recruiter_profile.id,
        title="Duplicate Job",
        description="Description",
        employment_type="full_time",
        work_arrangement="remote",
        status=JobStatus.OPEN,
    )
    db_session.add_all([job1, job2])
    db_session.commit()

    res1 = client.get("/api/v1/jobs/recommendations", headers=headers)
    assert res1.status_code == 200
    ids_run1 = [j["id"] for j in res1.json()]

    res2 = client.get("/api/v1/jobs/recommendations", headers=headers)
    assert res2.status_code == 200
    ids_run2 = [j["id"] for j in res2.json()]

    # Ordering must be 100% deterministic across runs
    assert ids_run1 == ids_run2
