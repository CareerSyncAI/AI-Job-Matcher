from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.models.entities import (
    CandidateProfile,
    Job,
    RecruiterProfile,
    Resume,
    ResumeAnalysisRun,
    User,
)
from app.models.enums import AttentionReason, ProcessingStatus, ResumeAnalysisStatus, UserRole
from app.security.passwords import hash_password
from app.services.resume_analysis import ResumeAnalysisService
from app.services.resumes import ResumeService
from app.services.semantic_matcher import AIServiceDiagnosticMatcher, SublinearTFCosineMatcher


def _create_recruiter_and_job(db_session):
    u = User(
        email=f"recruiter_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.RECRUITER,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()

    rec = RecruiterProfile(user_id=u.id, organization_name="Acme Corp")
    db_session.add(rec)
    db_session.flush()

    job = Job(
        recruiter_id=rec.id,
        title="Senior Python Backend Engineer",
        employment_type="full_time",
        work_arrangement="remote",
        description="Design and maintain Python and FastAPI APIs.",
    )
    db_session.add(job)
    db_session.commit()
    return rec, job


def test_stale_resume_processing_recovery(db_session):
    """Verify that abandoned resumes in PROCESSING status are recovered to NEEDS_ATTENTION."""
    rec, job = _create_recruiter_and_job(db_session)
    stale_time = datetime.now(UTC) - timedelta(minutes=15)

    resume = Resume(
        ingestion_job_id=job.id,
        original_filename="stale_resume.pdf",
        storage_key=f"storage_{uuid4().hex}.pdf",
        mime_type="application/pdf",
        byte_size=2048,
        sha256=uuid4().hex + uuid4().hex,
        processing_status=ProcessingStatus.PROCESSING,
        created_at=stale_time,
        updated_at=stale_time,
    )
    db_session.add(resume)
    db_session.commit()

    recovered_count = ResumeService.recover_stale_processing(db_session, timeout_seconds=60)
    assert recovered_count >= 1

    db_session.refresh(resume)
    assert resume.processing_status == ProcessingStatus.NEEDS_ATTENTION
    assert resume.needs_attention_reason == AttentionReason.ANALYSIS_FAILED


def test_global_expired_analysis_runs_recovery(db_session):
    """Verify ResumeAnalysisService.recover_all_expired_runs marks all expired runs across resumes as failed."""
    u = User(
        email=f"cand_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.CANDIDATE,
        is_active=True,
    )
    db_session.add(u)
    db_session.flush()

    cand = CandidateProfile(user_id=u.id, email=u.email, name="John Candidate")
    db_session.add(cand)
    db_session.flush()

    resume = Resume(
        candidate_id=cand.id,
        original_filename="resume.pdf",
        storage_key=f"key_{uuid4().hex}.pdf",
        mime_type="application/pdf",
        byte_size=1024,
        sha256=uuid4().hex + uuid4().hex,
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(resume)
    db_session.commit()

    expired_run = ResumeAnalysisRun(
        resume_id=resume.id,
        initiated_by_user_id=u.id,
        status=ResumeAnalysisStatus.RUNNING,
        current_stage="analyzing_ats",
        attempt_number=1,
        lease_expires_at=datetime.now(UTC) - timedelta(minutes=5),
        created_at=datetime.now(UTC) - timedelta(minutes=10),
        updated_at=datetime.now(UTC) - timedelta(minutes=6),
    )
    db_session.add(expired_run)
    db_session.commit()

    recovered = ResumeAnalysisService.recover_all_expired_runs(db_session)
    assert recovered >= 1

    db_session.refresh(expired_run)
    assert expired_run.status == ResumeAnalysisStatus.FAILED
    assert expired_run.failure_code == "worker_lease_expired"
    assert expired_run.current_stage == "failed"


def test_ai_diagnostic_matcher_handles_unconfigured_gracefully():
    """Verify that when AI service URL or key is unset, matcher reports disabled without error."""
    matcher = AIServiceDiagnosticMatcher(
        base_url="",
        api_key="",
        fallback_matcher=SublinearTFCosineMatcher(),
    )

    result = matcher.match(
        candidate_text="Experienced Python and FastAPI backend software developer",
        job_text="Looking for a Python software developer with FastAPI experience",
        candidate_skills=["Python", "FastAPI"],
        job_skills=["Python", "FastAPI"],
    )

    assert result.similarity_score > 0
    assert "ai_service" in result.diagnostics
    assert result.diagnostics["ai_service"]["status"] == "disabled"
    assert result.diagnostics["ai_service"]["reason"] == "unconfigured"


def test_inline_processing_skips_already_completed_resume(db_session, monkeypatch):
    """Verify _process_resume_inline immediately aborts if resume is already completed."""
    from app.api.v1.resumes import _process_resume_inline

    rec, job = _create_recruiter_and_job(db_session)
    resume = Resume(
        ingestion_job_id=job.id,
        original_filename="completed.pdf",
        storage_key=f"completed_{uuid4().hex}.pdf",
        mime_type="application/pdf",
        byte_size=1024,
        sha256=uuid4().hex + uuid4().hex,
        processing_status=ProcessingStatus.COMPLETED,
        extracted_text="Python and Django developer",
    )
    db_session.add(resume)
    db_session.commit()

    # Call _process_resume_inline on the already completed resume
    _process_resume_inline(resume.id, job.id)

    db_session.refresh(resume)
    assert resume.processing_status == ProcessingStatus.COMPLETED
