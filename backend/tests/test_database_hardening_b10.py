from __future__ import annotations

from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app.models.entities import (
    Application,
    CandidateProfile,
    EvaluatedSkill,
    EvaluationRun,
    EvidenceClaim,
    Job,
    JobSkill,
    MatchResult,
    RecruiterProfile,
    Resume,
    ResumeAnalysisRun,
    User,
)
from app.models.enums import (
    AttentionReason,
    EvaluatedSkillStatus,
    EvaluationStatus,
    EvidenceConfidence,
    EvidenceKind,
    JobStatus,
    ProcessingStatus,
    ResumeAnalysisStatus,
    UserRole,
)
from app.security.passwords import hash_password


def test_sqlite_json_and_enum_serialization(db_session):
    """Verify that JSON columns, UUIDs, and Enums persist and deserialize correctly in SQLite."""
    user = User(
        email=f"db_test_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.CANDIDATE,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    edu_dict = {
        "degree": "Master of Science",
        "institution": "Stanford University",
        "skills": ["Python", "FastAPI", "SQL"],
        "nested": {"gpa": 3.9, "honors": True},
    }
    candidate = CandidateProfile(
        user_id=user.id,
        email=user.email,
        name="Test Candidate",
        total_experience_years=4.5,
        education=edu_dict,
    )
    db_session.add(candidate)
    db_session.commit()

    # Query back in a clean session
    fetched = db_session.get(CandidateProfile, candidate.id)
    assert fetched is not None
    assert fetched.user.role == UserRole.CANDIDATE
    assert fetched.education["degree"] == "Master of Science"
    assert fetched.education["nested"]["honors"] is True
    assert fetched.education["skills"] == ["Python", "FastAPI", "SQL"]


def test_transaction_rollback_and_savepoint_isolation(db_session):
    """Verify that an inner savepoint error rolls back cleanly without breaking the outer transaction."""
    user = User(
        email=f"outer_tx_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.RECRUITER,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    recruiter = RecruiterProfile(user_id=user.id, organization_name="Alpha Corp")
    db_session.add(recruiter)
    db_session.flush()

    # Create job in outer transaction
    job = Job(
        recruiter_id=recruiter.id,
        title="Software Engineer",
        description="Role description",
        employment_type="Full-time",
        work_arrangement="On-site",
        status=JobStatus.OPEN,
    )
    db_session.add(job)
    db_session.flush()

    # Attempt an invalid operation inside a nested savepoint
    try:
        with db_session.begin_nested():
            # Duplicate user email violation
            duplicate_user = User(
                email=user.email,
                password_hash=hash_password("Pass123!"),
                role=UserRole.CANDIDATE,
                is_active=True,
            )
            db_session.add(duplicate_user)
            db_session.flush()
    except IntegrityError:
        # Savepoint rolled back
        pass

    # The outer transaction should still be healthy and committable
    db_session.commit()

    # Verify job and user were committed despite inner savepoint failure
    assert db_session.get(User, user.id) is not None
    assert db_session.get(Job, job.id) is not None


def test_cascade_delete_job_and_skills(db_session):
    """Verify deleting a job cascades cleanly to JobSkill children."""
    user = User(
        email=f"cascade_rec_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.RECRUITER,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    recruiter = RecruiterProfile(user_id=user.id)
    db_session.add(recruiter)
    db_session.flush()

    job = Job(
        recruiter_id=recruiter.id,
        title="Backend Developer",
        description="Description",
        employment_type="Full-time",
        work_arrangement="Remote",
        status=JobStatus.DRAFT,
    )
    job.skills = [
        JobSkill(name="Python", normalized_name="python", required=True),
        JobSkill(name="FastAPI", normalized_name="fastapi", required=False),
    ]
    db_session.add(job)
    db_session.commit()

    job_id = job.id
    skill_ids = [s.id for s in job.skills]
    assert len(skill_ids) == 2

    # Delete job
    db_session.delete(job)
    db_session.commit()

    # Verify job and associated skills were removed
    assert db_session.get(Job, job_id) is None
    for s_id in skill_ids:
        assert db_session.get(JobSkill, s_id) is None


def test_cascade_delete_evaluation_and_match_results(db_session):
    """Verify deleting an EvaluationRun cascades to MatchResult, EvaluatedSkill, and EvidenceClaim."""
    cand_user = User(
        email=f"cand_eval_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.CANDIDATE,
        is_active=True,
    )
    rec_user = User(
        email=f"rec_eval_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.RECRUITER,
        is_active=True,
    )
    db_session.add_all([cand_user, rec_user])
    db_session.flush()

    candidate = CandidateProfile(user_id=cand_user.id, email=cand_user.email)
    recruiter = RecruiterProfile(user_id=rec_user.id)
    db_session.add_all([candidate, recruiter])
    db_session.flush()

    job = Job(
        recruiter_id=recruiter.id,
        title="ML Engineer",
        description="ML Role",
        employment_type="Full-time",
        work_arrangement="Remote",
        status=JobStatus.OPEN,
    )
    db_session.add(job)
    db_session.flush()

    resume = Resume(
        candidate_id=candidate.id,
        original_filename="candidate_resume.pdf",
        storage_key=f"dummy_path_{uuid4().hex}.pdf",
        mime_type="application/pdf",
        byte_size=1024,
        sha256="b" * 64,
        processing_status=ProcessingStatus.COMPLETED,
    )
    db_session.add(resume)
    db_session.flush()

    app = Application(job_id=job.id, candidate_id=candidate.id, resume_id=resume.id)
    db_session.add(app)
    db_session.flush()

    eval_run = EvaluationRun(
        application_id=app.id,
        status=EvaluationStatus.COMPLETED,
        scoring_version="deterministic-v2-taxonomy",
        weights_used={"skills": 50, "experience": 30, "education": 10, "semantic": 10},
    )
    db_session.add(eval_run)
    db_session.flush()

    match_result = MatchResult(
        evaluation_run_id=eval_run.id,
        overall_score=88.5,
        skills_score=90.0,
        experience_score=85.0,
        education_score=80.0,
        semantic_score=88.0,
        rapidfuzz_score=85.0,
        tenure_delta_years=1.0,
        signal_quality="high",
        ranking_attribution={"matched": ["Python"]},
        why_ranked_here=["Strong skills"],
        why_not_higher=[],
    )
    db_session.add(match_result)
    db_session.flush()

    eval_skill = EvaluatedSkill(
        match_result_id=match_result.id,
        name="Python",
        status=EvaluatedSkillStatus.MATCHED,
    )
    claim = EvidenceClaim(
        match_result_id=match_result.id,
        claim_type="skill_match",
        claim_text="Python experience",
        source_snippet="5 years Python",
        confidence=EvidenceConfidence.HIGH,
        evidence_kind=EvidenceKind.DIRECT,
    )
    db_session.add_all([eval_skill, claim])
    db_session.commit()

    run_id = eval_run.id
    mr_id = match_result.id
    es_id = eval_skill.id
    claim_id = claim.id

    # Delete EvaluationRun
    db_session.delete(eval_run)
    db_session.commit()

    assert db_session.get(EvaluationRun, run_id) is None
    assert db_session.get(MatchResult, mr_id) is None
    assert db_session.get(EvaluatedSkill, es_id) is None
    assert db_session.get(EvidenceClaim, claim_id) is None


def test_resume_analysis_run_persistence_and_enums(db_session):
    """Verify ResumeAnalysisRun enum statuses, error codes, and relationships persist accurately."""
    user = User(
        email=f"cand_analysis_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=UserRole.CANDIDATE,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    candidate = CandidateProfile(user_id=user.id, email=user.email)
    db_session.add(candidate)
    db_session.flush()

    resume = Resume(
        candidate_id=candidate.id,
        original_filename="test_resume.docx",
        storage_key=f"test_resume_{uuid4().hex}.docx",
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        byte_size=2048,
        sha256="c" * 64,
        processing_status=ProcessingStatus.NEEDS_ATTENTION,
        needs_attention_reason=AttentionReason.PARSE_FAILED,
    )
    db_session.add(resume)
    db_session.flush()

    analysis_run = ResumeAnalysisRun(
        resume_id=resume.id,
        initiated_by_user_id=user.id,
        status=ResumeAnalysisStatus.FAILED,
        current_stage="parsing",
        failure_code="worker_timeout",
        failure_detail="Process exceeded execution time limit",
        attempt_number=2,
    )
    db_session.add(analysis_run)
    db_session.commit()

    fetched = db_session.get(ResumeAnalysisRun, analysis_run.id)
    assert fetched is not None
    assert fetched.status == ResumeAnalysisStatus.FAILED
    assert fetched.failure_code == "worker_timeout"
    assert fetched.attempt_number == 2
    assert fetched.resume.processing_status == ProcessingStatus.NEEDS_ATTENTION
