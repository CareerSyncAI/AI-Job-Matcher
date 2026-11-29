from __future__ import annotations

from unittest.mock import MagicMock, patch
from uuid import uuid4

from sqlalchemy import event
from sqlalchemy.orm import selectinload

from app.models.entities import (
    Application,
    CandidateProfile,
    EvaluationRun,
    Job,
    MatchResult,
    RecruiterNote,
    RecruiterProfile,
    Resume,
    ResumeAnalysisRun,
    User,
)
from app.models.enums import (
    EvaluationStatus,
    JobStatus,
    ProcessingStatus,
    ResumeAnalysisStatus,
    UserRole,
)
from app.security.passwords import hash_password
from app.services.evaluation import EvaluationService
from app.services.resume_analysis import _recover_expired_runs
from app.services.semantic_matcher import AIServiceDiagnosticMatcher


def _create_user(db_session, role: UserRole) -> User:
    user = User(
        email=f"perf_user_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=role,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


def test_ai_service_diagnostic_matcher_caches_duplicate_requests():
    """Verify AIServiceDiagnosticMatcher caches responses by content hash to prevent duplicate AI calls."""
    matcher = AIServiceDiagnosticMatcher(base_url="http://mock-ai:8001", api_key="test-key")

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None
    mock_response.json.return_value = {
        "status": "ok",
        "method": "embedding",
        "raw_similarity": 0.88,
        "similarity_index": 88.0,
        "semantic_similarity_score": 88.0,
        "model_info": {"model": "text-embedding-3-small"},
        "diagnostics": {"latency_ms": 42.0},
    }

    candidate_text = f"Experienced Python engineer specializing in FastAPI and PostgreSQL {uuid4().hex}"
    job_text = f"Senior Backend Developer with Python and SQL experience {uuid4().hex}"

    with patch("httpx.Client.post", return_value=mock_response) as mock_post:
        res1 = matcher.match(candidate_text=candidate_text, job_text=job_text)
        assert mock_post.call_count == 1
        assert res1.diagnostics["ai_service"]["raw_similarity"] == 0.88
        assert res1.diagnostics["ai_service"]["status"] == "ok"

        # Call again with identical inputs
        res2 = matcher.match(candidate_text=candidate_text, job_text=job_text)
        # Should not make a second HTTP call
        assert mock_post.call_count == 1
        assert res2.diagnostics["ai_service"]["raw_similarity"] == 0.88
        assert res2.diagnostics["ai_service"]["status"] == "ok"


def test_recover_expired_runs_fast_path(db_session):
    """Verify _recover_expired_runs returns immediately without UPDATE queries when no runs are active."""
    cand_user = _create_user(db_session, UserRole.CANDIDATE)
    cand = CandidateProfile(user_id=cand_user.id, email=cand_user.email, name="Fast Path Cand")
    db_session.add(cand)
    db_session.flush()

    resume = Resume(
        candidate_id=cand.id,
        original_filename="resume.pdf",
        storage_key=f"k_{uuid4().hex}.pdf",
        mime_type="application/pdf",
        byte_size=1024,
        sha256="a" * 64,
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(resume)
    db_session.flush()

    # Create only a COMPLETED run (no active runs)
    run = ResumeAnalysisRun(
        resume_id=resume.id,
        status=ResumeAnalysisStatus.COMPLETED,
        current_stage="complete",
    )
    db_session.add(run)
    db_session.commit()

    query_count = 0

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        nonlocal query_count
        query_count += 1
        return statement, parameters

    engine = db_session.bind
    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        recovered = _recover_expired_runs(db_session, resume_id=resume.id)
        assert recovered == 0
        # Exactly 1 SELECT query was executed to check for active runs, 0 UPDATE queries
        assert query_count == 1
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)


def test_candidate_card_n_plus_one_elimination(db_session):
    """Verify EvaluationService.get_candidate_card does not trigger queries when relations are preloaded."""
    rec_user = _create_user(db_session, UserRole.RECRUITER)
    rec = RecruiterProfile(user_id=rec_user.id, organization_name="Perf Corp")
    db_session.add(rec)
    db_session.flush()

    job = Job(
        recruiter_id=rec.id,
        title="Performance Engineer",
        employment_type="full_time",
        work_arrangement="remote",
        description="High throughput systems",
        status=JobStatus.OPEN,
    )
    db_session.add(job)
    db_session.flush()

    # Create 3 candidates, applications, evaluation runs, and notes
    created_apps = []
    for i in range(3):
        cand_user = _create_user(db_session, UserRole.CANDIDATE)
        cand = CandidateProfile(user_id=cand_user.id, email=cand_user.email, name=f"Candidate {i}")
        db_session.add(cand)
        db_session.flush()

        res = Resume(
            candidate_id=cand.id,
            original_filename=f"res_{i}.pdf",
            storage_key=f"k_{uuid4().hex}.pdf",
            mime_type="application/pdf",
            byte_size=2048,
            sha256=uuid4().hex + uuid4().hex,
            processing_status=ProcessingStatus.COMPLETED,
            extracted_text="Python high performance concurrency",
        )
        db_session.add(res)
        db_session.flush()

        app = Application(candidate_id=cand.id, job_id=job.id, resume_id=res.id)
        db_session.add(app)
        db_session.flush()

        run = EvaluationRun(
            application_id=app.id,
            status=EvaluationStatus.COMPLETED,
            scoring_version="deterministic-v2-taxonomy",
            weights_used={"skills": 50, "experience": 50, "education": 0, "semantic": 0},
            configuration_hash="hash_123",
        )
        db_session.add(run)
        db_session.flush()

        mr = MatchResult(
            id=uuid4(),
            evaluation_run_id=run.id,
            overall_score=85.0,
            skills_score=80.0,
            experience_score=90.0,
            education_score=0.0,
            semantic_score=0.0,
            rapidfuzz_score=0.0,
            signal_quality="clean_match",
            ranking_attribution={},
            why_ranked_here=[],
            why_not_higher=[],
        )
        db_session.add(mr)
        db_session.flush()

        note = RecruiterNote(
            application_id=app.id,
            recruiter_id=rec.id,
            body="Strong candidate for performance role.",
        )
        db_session.add(note)
        db_session.flush()
        created_apps.append(app)

    db_session.commit()

    # Query with preloading (as implemented in list_job_candidates)
    preloaded_apps = (
        db_session.query(Application)
        .options(
            selectinload(Application.job).selectinload(Job.skills),
            selectinload(Application.candidate),
            selectinload(Application.resume),
            selectinload(Application.evaluation_runs)
            .selectinload(EvaluationRun.match_result)
            .selectinload(MatchResult.evaluated_skills),
            selectinload(Application.evaluation_runs)
            .selectinload(EvaluationRun.match_result)
            .selectinload(MatchResult.evidence_claims),
            selectinload(Application.notes),
        )
        .filter(Application.job_id == job.id)
        .all()
    )

    query_count = 0

    def before_cursor_execute(conn, cursor, statement, parameters, context, executemany):
        nonlocal query_count
        query_count += 1
        return statement, parameters

    engine = db_session.bind
    event.listen(engine, "before_cursor_execute", before_cursor_execute)
    try:
        cards = [
            EvaluationService.get_candidate_card(db_session, application=app, recruiter_id=rec.id)
            for app in preloaded_apps
        ]
        assert len(cards) == 3
        # Zero additional queries executed during card construction for 3 applications!
        assert query_count == 0
    finally:
        event.remove(engine, "before_cursor_execute", before_cursor_execute)
