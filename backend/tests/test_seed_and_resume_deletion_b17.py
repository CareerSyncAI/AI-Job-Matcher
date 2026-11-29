"""Regression tests for Phase B17: Safe Demonstration Dataset & Resume Management.

Validates:
1. seed.py target database URL sanitization and connectivity guard.
2. Refusal to write to fallback SQLite database when target is unreachable.
3. Candidate ownership enforcement on resume deletion.
4. Recruiter prohibition from deleting candidate resumes.
5. 409 Conflict protecting historical evaluation records when a resume is attached to an application.
6. Safe deletion of unattached resumes with cascading analysis cleanup.
"""

from __future__ import annotations

from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.models.entities import (
    Application,
    CandidateProfile,
    Job,
    RecruiterProfile,
    Resume,
    ResumeAnalysisRun,
    User,
)
from app.models.enums import ApplicationStatus, JobStatus, ProcessingStatus, UserRole
from app.security.passwords import hash_password
from app.security.tokens import create_access_token
from seed import _sanitize_db_url, verify_and_get_db_target


def test_sanitize_db_url_masks_credentials():
    pg_url = "postgresql+psycopg://app_user:SuperSecretPassword123@db.prod.internal:5432/careersync_prod"
    sanitized = _sanitize_db_url(pg_url)
    assert "SuperSecretPassword123" not in sanitized
    assert "app_user:***@" in sanitized
    assert "db.prod.internal:5432/careersync_prod" in sanitized


def test_verify_target_db_refuses_unreachable():
    with patch("seed.engine.connect", side_effect=ConnectionRefusedError("Connection refused")):
        with pytest.raises(RuntimeError) as exc_info:
            verify_and_get_db_target()
        assert "Refusing to write demonstration data" in str(exc_info.value)


@pytest.fixture
def candidate_user_and_profile(db_session):
    user = User(
        email=f"cand_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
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
def recruiter_user_and_profile(db_session):
    user = User(
        email=f"rec_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.RECRUITER,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = RecruiterProfile(user_id=user.id, organization_name="Nexus Labs")
    db_session.add(profile)
    db_session.commit()
    db_session.refresh(user)
    db_session.refresh(profile)
    token, _ = create_access_token(user.id, user.role)
    return user, profile, token


def test_safe_resume_deletion_unattached(client: TestClient, db_session, candidate_user_and_profile):
    user, profile, token = candidate_user_and_profile
    headers = {"Authorization": f"Bearer {token}"}

    # Create unattached resume
    resume = Resume(
        candidate_id=profile.id,
        original_filename="failed_resume.pdf",
        storage_key="test_storage_key_failed.pdf",
        byte_size=1200,
        sha256="f" * 64,
        mime_type="application/pdf",
        processing_status=ProcessingStatus.NEEDS_ATTENTION,
    )
    db_session.add(resume)
    db_session.flush()

    # Create an associated analysis run
    run = ResumeAnalysisRun(
        resume_id=resume.id,
        status="failed",
        current_stage="parse",
        attempt_number=1,
    )
    db_session.add(run)
    db_session.commit()

    with patch("app.services.resumes.ResumeService.delete_storage_key") as mock_storage_del:
        res = client.delete(f"/api/v1/resumes/{resume.id}", headers=headers)
        assert res.status_code == 204
        mock_storage_del.assert_called_once_with(resume.storage_key, db=db_session)

    # Verify resume and run records are removed
    assert db_session.get(Resume, resume.id) is None
    assert db_session.query(ResumeAnalysisRun).filter_by(resume_id=resume.id).count() == 0


def test_resume_deletion_conflict_when_attached_to_application(
    client: TestClient, db_session, candidate_user_and_profile, recruiter_user_and_profile
):
    _, cand_profile, cand_token = candidate_user_and_profile
    _, rec_profile, _ = recruiter_user_and_profile
    headers = {"Authorization": f"Bearer {token}"} if (token := cand_token) else {}

    resume = Resume(
        candidate_id=cand_profile.id,
        original_filename="submitted_resume.pdf",
        storage_key="submitted_key.pdf",
        byte_size=1500,
        sha256="e" * 64,
        mime_type="application/pdf",
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(resume)
    db_session.flush()

    job = Job(
        recruiter_id=rec_profile.id,
        title="Distributed Systems Lead",
        description="Build distributed raft clusters",
        employment_type="full_time",
        work_arrangement="remote",
        status=JobStatus.OPEN,
    )
    db_session.add(job)
    db_session.flush()

    application = Application(
        job_id=job.id,
        candidate_id=cand_profile.id,
        resume_id=resume.id,
        status=ApplicationStatus.NEW,
    )
    db_session.add(application)
    db_session.commit()

    # Attempting to delete resume must return 409 Conflict
    res = client.delete(f"/api/v1/resumes/{resume.id}", headers=headers)
    assert res.status_code == 409
    error_msg = res.json().get("error", {}).get("message", "").lower()
    assert "associated with submitted job application" in error_msg
    assert "historical evaluation records" in error_msg

    # Verify resume still exists
    assert db_session.get(Resume, resume.id) is not None


def test_recruiter_cannot_delete_candidate_resume(
    client: TestClient, db_session, candidate_user_and_profile, recruiter_user_and_profile
):
    _, cand_profile, _ = candidate_user_and_profile
    _, _, rec_token = recruiter_user_and_profile
    rec_headers = {"Authorization": f"Bearer {rec_token}"}

    resume = Resume(
        candidate_id=cand_profile.id,
        original_filename="cand_resume.pdf",
        storage_key="key.pdf",
        byte_size=1000,
        sha256="d" * 64,
        mime_type="application/pdf",
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(resume)
    db_session.commit()

    res = client.delete(f"/api/v1/resumes/{resume.id}", headers=rec_headers)
    assert res.status_code == 403
    error_msg = res.json().get("error", {}).get("message", "").lower()
    assert "recruiters cannot delete" in error_msg


def test_resume_deletion_conflict_when_analysis_active(
    client: TestClient, db_session, candidate_user_and_profile
):
    _, cand_profile, cand_token = candidate_user_and_profile
    headers = {"Authorization": f"Bearer {cand_token}"}

    resume = Resume(
        candidate_id=cand_profile.id,
        original_filename="active_resume.pdf",
        storage_key="active_key.pdf",
        byte_size=1200,
        sha256="f" * 64,
        mime_type="application/pdf",
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(resume)
    db_session.flush()

    active_run = ResumeAnalysisRun(
        resume_id=resume.id,
        status="running",
        current_stage="extract",
        attempt_number=1,
    )
    db_session.add(active_run)
    db_session.commit()

    res = client.delete(f"/api/v1/resumes/{resume.id}", headers=headers)
    assert res.status_code == 409
    error_msg = res.json().get("error", {}).get("message", "").lower()
    assert "in progress" in error_msg
    assert db_session.get(Resume, resume.id) is not None


def test_resume_deletion_cleans_storage_after_db_removal(
    client: TestClient, db_session, candidate_user_and_profile
):
    _, cand_profile, cand_token = candidate_user_and_profile
    headers = {"Authorization": f"Bearer {cand_token}"}

    resume = Resume(
        candidate_id=cand_profile.id,
        original_filename="cleanup_order.pdf",
        storage_key="cleanup_order_key.pdf",
        byte_size=1200,
        sha256="1" * 64,
        mime_type="application/pdf",
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(resume)
    db_session.commit()
    resume_id = resume.id

    observed_db_state: list[bool] = []

    def _spy_delete_storage_key(storage_key: str, db=None) -> bool:
        referenced = db.query(Resume).filter(Resume.storage_key == storage_key).first() if db else None
        observed_db_state.append(referenced is None)
        return True

    with patch("app.services.resumes.ResumeService.delete_storage_key", side_effect=_spy_delete_storage_key):
        res = client.delete(f"/api/v1/resumes/{resume_id}", headers=headers)
        assert res.status_code == 204

    assert observed_db_state == [True]
