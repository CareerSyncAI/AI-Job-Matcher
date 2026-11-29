import uuid

import pytest
from fastapi.testclient import TestClient

from app.models.entities import (
    Application,
    CandidateProfile,
    Job,
    JobSkill,
    RecruiterProfile,
    Resume,
    ResumeAnalysisRun,
    User,
)
from app.models.enums import (
    ApplicationStatus,
    JobStatus,
    ProcessingStatus,
    ResumeAnalysisStatus,
    UserRole,
)
from app.security.passwords import hash_password
from app.security.tokens import create_access_token
from app.services.evaluation import DeterministicEvaluationEngine
from app.services.scoring import Weights
from app.services.taxonomy import taxonomy


@pytest.fixture
def auth_candidate(db_session):
    user = User(
        email=f"cand_{uuid.uuid4().hex[:8]}@example.com",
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
def recruiter_profile(db_session):
    user = User(
        email=f"rec_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("pw"),
        role=UserRole.RECRUITER,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    profile = RecruiterProfile(user_id=user.id, organization_name="Acme Tech Solutions")
    db_session.add(profile)
    db_session.commit()
    db_session.refresh(profile)
    return profile


def test_b22_precomputed_candidate_data_evaluation_parity():
    """Verify precomputed candidate data produces identical scores to unoptimized evaluation."""
    engine = DeterministicEvaluationEngine()
    weights = Weights(50, 30, 10, 10)

    resume_text = (
        "Experienced Python software engineer with FastAPI, Docker, and PostgreSQL expertise. "
        "Built distributed backend microservices handling high throughput."
    )
    candidate = CandidateProfile(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Jane Developer",
        headline="Senior Python Engineer",
        total_experience_years=5.0,
        education={"degree": "Bachelor of Science", "skills": ["Python", "FastAPI", "SQL"]},
    )
    resume = Resume(
        id=uuid.uuid4(),
        candidate_id=candidate.id,
        extracted_text=resume_text,
        processing_status=ProcessingStatus.COMPLETED,
    )
    job = Job(
        id=uuid.uuid4(),
        title="Python Backend Developer",
        description="Looking for Python and FastAPI backend developers.",
        skills_weight=50,
        experience_weight=30,
        education_weight=10,
        semantic_weight=10,
        experience_min_years=3.0,
        education_required="Bachelor",
        status=JobStatus.OPEN,
        employment_type="Full-time",
        work_arrangement="remote",
    )
    job.skills = [
        JobSkill(id=uuid.uuid4(), job_id=job.id, name="Python", required=True),
        JobSkill(id=uuid.uuid4(), job_id=job.id, name="FastAPI", required=True),
        JobSkill(id=uuid.uuid4(), job_id=job.id, name="Docker", required=False),
        JobSkill(id=uuid.uuid4(), job_id=job.id, name="Kubernetes", required=False),
    ]

    res_normal = engine.evaluate(
        job=job,
        candidate=candidate,
        resume=resume,
        weights=weights,
    )

    skill_evidence = taxonomy.extract_skill_evidence_from_text(resume_text)
    detected_skills_map = {s["canonical_name"].casefold(): s for s in skill_evidence["supported"]}
    unsupported_skills_map = {s["canonical_name"].casefold(): s for s in skill_evidence["unsupported"]}
    candidate_declared_skills = {"python", "fastapi", "sql"}
    valid_declared = {s for s in candidate_declared_skills if s not in unsupported_skills_map}
    all_candidate_skills = set(detected_skills_map.keys()).union(valid_declared)
    candidate_corpus = f"{candidate.name or ''} {candidate.headline or ''} {resume_text} {' '.join(all_candidate_skills)}"

    precomputed = {
        "detected_skills_map": detected_skills_map,
        "unsupported_skills_map": unsupported_skills_map,
        "all_candidate_skills": all_candidate_skills,
        "candidate_years_raw": candidate.total_experience_years,
        "candidate_degree": "Bachelor of Science",
        "candidate_corpus": candidate_corpus,
    }

    res_precomputed = engine.evaluate(
        job=job,
        candidate=candidate,
        resume=resume,
        weights=weights,
        precomputed_candidate_data=precomputed,
    )

    assert res_normal["overall_score"] == res_precomputed["overall_score"]
    assert res_normal["skills_score"] == res_precomputed["skills_score"]
    assert res_normal["experience_score"] == res_precomputed["experience_score"]
    assert res_normal["education_score"] == res_precomputed["education_score"]
    assert res_normal["semantic_score"] == res_precomputed["semantic_score"]


def test_b23_b25_application_metadata_and_withdrawal(client: TestClient, db_session, auth_candidate, recruiter_profile):
    """Test ApplicationResponse enrichment (B25) and withdrawal workflow (B23)."""
    user, candidate, token = auth_candidate
    recruiter = recruiter_profile

    job = Job(
        title="Senior Site Reliability Engineer",
        description="Operate cloud infrastructure.",
        location="Remote - US",
        status=JobStatus.OPEN,
        recruiter_id=recruiter.id,
        employment_type="Full-time",
        work_arrangement="remote",
        skills_weight=35,
        experience_weight=35,
        education_weight=15,
        semantic_weight=15,
    )
    db_session.add(job)
    db_session.flush()

    resume = Resume(
        candidate_id=candidate.id,
        storage_key="dummy_key",
        original_filename="alex_smith_resume.pdf",
        extracted_text="Linux, Kubernetes, Python, Terraform",
        processing_status=ProcessingStatus.COMPLETED,
        mime_type="application/pdf",
        byte_size=1024,
        sha256="a" * 64,
    )
    db_session.add(resume)
    db_session.flush()

    application = Application(
        job_id=job.id,
        candidate_id=candidate.id,
        resume_id=resume.id,
        status=ApplicationStatus.NEW,
    )
    db_session.add(application)
    db_session.commit()

    headers = {"Authorization": f"Bearer {token}"}

    # Test GET /applications/me returns enriched metadata (B25)
    resp = client.get("/api/v1/applications/me", headers=headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert len(data) == 1
    app_data = data[0]
    assert app_data["job_title"] == "Senior Site Reliability Engineer"
    assert app_data["company_name"] == "Acme Tech Solutions"
    assert app_data["location"] == "Remote - US"
    assert app_data["is_job_closed"] is False
    assert app_data["status"] == "new"

    # Test withdrawal workflow POST /applications/{id}/withdraw (B23)
    withdraw_resp = client.post(
        f"/api/v1/applications/{application.id}/withdraw",
        headers=headers,
    )
    assert withdraw_resp.status_code == 200, withdraw_resp.text
    withdraw_data = withdraw_resp.json()
    assert withdraw_data["status"] == "withdrawn"
    assert withdraw_data["job_title"] == "Senior Site Reliability Engineer"
    assert len(withdraw_data["status_history"]) >= 1
    assert withdraw_data["status_history"][-1]["to_status"] == "withdrawn"

    # Verify withdrawing an already-withdrawn application raises 409 Conflict
    conflict_resp = client.post(
        f"/api/v1/applications/{application.id}/withdraw",
        headers=headers,
    )
    assert conflict_resp.status_code == 409


def test_b24_closed_job_application_rejection(client: TestClient, db_session, auth_candidate, recruiter_profile):
    """Test that applying to a closed job returns 409 Conflict (B24)."""
    user, candidate, token = auth_candidate
    recruiter = recruiter_profile

    closed_job = Job(
        title="Archived Role",
        description="No longer accepting applications",
        status=JobStatus.CLOSED,
        recruiter_id=recruiter.id,
        employment_type="Full-time",
        work_arrangement="onsite",
        skills_weight=35,
        experience_weight=35,
        education_weight=15,
        semantic_weight=15,
    )
    db_session.add(closed_job)
    db_session.flush()

    resume = Resume(
        candidate_id=candidate.id,
        storage_key="test_key",
        original_filename="resume.pdf",
        processing_status=ProcessingStatus.COMPLETED,
        mime_type="application/pdf",
        byte_size=1024,
        sha256="b" * 64,
    )
    db_session.add(resume)
    db_session.commit()

    headers = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        f"/api/v1/jobs/{closed_job.id}/applications",
        json={"resume_id": str(resume.id)},
        headers=headers,
    )
    assert resp.status_code == 409
    body = resp.json()
    err_msg = body.get("error", {}).get("message", "") or body.get("detail", "")
    assert "closed" in err_msg.lower()


def test_b21_resume_deletion_conflict_when_run_active(client: TestClient, db_session, auth_candidate):
    """Test that deleting a resume with an active analysis run raises 409 Conflict (B21)."""
    user, candidate, token = auth_candidate

    resume = Resume(
        candidate_id=candidate.id,
        storage_key="test_key",
        original_filename="resume.pdf",
        processing_status=ProcessingStatus.COMPLETED,
        mime_type="application/pdf",
        byte_size=1024,
        sha256="c" * 64,
    )
    db_session.add(resume)
    db_session.flush()

    active_run = ResumeAnalysisRun(
        resume_id=resume.id,
        status=ResumeAnalysisStatus.RUNNING,
        attempt_number=1,
    )
    db_session.add(active_run)
    db_session.commit()

    headers = {"Authorization": f"Bearer {token}"}

    resp = client.delete(
        f"/api/v1/resumes/{resume.id}",
        headers=headers,
    )
    assert resp.status_code == 409
    body = resp.json()
    err_msg = body.get("error", {}).get("message", "") or body.get("detail", "")
    assert "in progress" in err_msg.lower()


def test_b29_account_isolation_and_terminal_withdrawal_conflict(client: TestClient, db_session, auth_candidate, recruiter_profile):
    """Verify candidate account isolation and rejection of terminal withdrawal (B29)."""
    user_a, cand_a, token_a = auth_candidate
    recruiter = recruiter_profile

    # Create candidate B
    user_b = User(
        email=f"cand_b_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("pw"),
        role=UserRole.CANDIDATE,
        is_active=True,
    )
    db_session.add(user_b)
    db_session.flush()
    cand_b = CandidateProfile(user_id=user_b.id, name="Candidate B")
    db_session.add(cand_b)
    db_session.commit()
    token_b, _ = create_access_token(user_b.id, user_b.role)

    # Job & Candidate A Application
    job = Job(
        title="DevOps Engineer",
        description="CI/CD and Cloud infrastructure",
        status=JobStatus.OPEN,
        recruiter_id=recruiter.id,
        employment_type="Full-time",
        work_arrangement="remote",
        skills_weight=35,
        experience_weight=35,
        education_weight=15,
        semantic_weight=15,
    )
    db_session.add(job)
    db_session.flush()

    resume_a = Resume(
        candidate_id=cand_a.id,
        storage_key="dummy_a",
        original_filename="a.pdf",
        processing_status=ProcessingStatus.COMPLETED,
        mime_type="application/pdf",
        byte_size=512,
        sha256="d" * 64,
    )
    db_session.add(resume_a)
    db_session.flush()

    app_a = Application(
        job_id=job.id,
        candidate_id=cand_a.id,
        resume_id=resume_a.id,
        status=ApplicationStatus.NEW,
    )
    db_session.add(app_a)
    db_session.commit()

    # Candidate B tries to withdraw Candidate A's application -> 404 Not Found (account isolation)
    resp_cross = client.post(
        f"/api/v1/applications/{app_a.id}/withdraw",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert resp_cross.status_code == 404

    # Candidate A withdraws own application -> 200 OK
    resp_withdraw = client.post(
        f"/api/v1/applications/{app_a.id}/withdraw",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert resp_withdraw.status_code == 200
    assert resp_withdraw.json()["status"] == "withdrawn"

    # Recruiter attempts to advance the withdrawn application -> 409 Conflict
    rec_user = db_session.get(User, recruiter.user_id)
    rec_token, _ = create_access_token(rec_user.id, rec_user.role)
    resp_rec = client.patch(
        f"/api/v1/applications/{app_a.id}/status",
        json={"status": "under_review"},
        headers={"Authorization": f"Bearer {rec_token}"},
    )
    assert resp_rec.status_code == 409
    body_rec = resp_rec.json()
    err_msg = body_rec.get("error", {}).get("message", "") or body_rec.get("detail", "")
    assert "cannot move from 'withdrawn'" in err_msg.lower()


def test_b29_audit_trail_emitted_on_withdrawal_and_resume_deletion(client: TestClient, db_session, auth_candidate, recruiter_profile):
    """Verify structured audit records exist for application_withdrawn and resume_deleted (B26/B29)."""
    from app.models.entities import AuditEvent

    user, candidate, token = auth_candidate
    recruiter = recruiter_profile

    job = Job(
        title="Security Engineer",
        description="AppSec and Compliance",
        status=JobStatus.OPEN,
        recruiter_id=recruiter.id,
        employment_type="Full-time",
        work_arrangement="remote",
        skills_weight=35,
        experience_weight=35,
        education_weight=15,
        semantic_weight=15,
    )
    db_session.add(job)
    db_session.flush()

    resume = Resume(
        candidate_id=candidate.id,
        storage_key="audit_test_key",
        original_filename="security_resume.pdf",
        processing_status=ProcessingStatus.COMPLETED,
        mime_type="application/pdf",
        byte_size=512,
        sha256="e" * 64,
    )
    db_session.add(resume)
    db_session.flush()

    app = Application(
        job_id=job.id,
        candidate_id=candidate.id,
        resume_id=resume.id,
        status=ApplicationStatus.NEW,
    )
    db_session.add(app)
    db_session.commit()

    headers = {"Authorization": f"Bearer {token}"}

    # 1. Withdraw application
    client.post(f"/api/v1/applications/{app.id}/withdraw", headers=headers)

    withdraw_event = (
        db_session.query(AuditEvent)
        .filter(AuditEvent.action == "application_withdrawn", AuditEvent.resource_id == app.id)
        .one_or_none()
    )
    assert withdraw_event is not None
    assert withdraw_event.actor_user_id == user.id
    assert withdraw_event.resource_type == "application"

    # 2. Delete an unattached resume
    standalone_resume = Resume(
        candidate_id=candidate.id,
        storage_key="unattached_key",
        original_filename="old_cv.pdf",
        processing_status=ProcessingStatus.COMPLETED,
        mime_type="application/pdf",
        byte_size=512,
        sha256="f" * 64,
    )
    db_session.add(standalone_resume)
    db_session.commit()

    res_del = client.delete(f"/api/v1/resumes/{standalone_resume.id}", headers=headers)
    assert res_del.status_code == 204

    del_event = (
        db_session.query(AuditEvent)
        .filter(AuditEvent.action == "resume_deleted", AuditEvent.resource_id == standalone_resume.id)
        .one_or_none()
    )
    assert del_event is not None
    assert del_event.actor_user_id == user.id
    assert del_event.metadata_json.get("filename") == "old_cv.pdf"


def test_b29_empirical_recommendation_performance_benchmark():
    """Empirically measure that precomputed candidate data improves evaluation throughput (B29)."""
    import time

    engine = DeterministicEvaluationEngine()
    weights = Weights(50, 30, 10, 10)

    resume_text = (
        "Principal Software Architect with deep experience in Python, FastAPI, Django, "
        "PostgreSQL, Redis, Apache Kafka, Docker, Kubernetes, AWS, Terraform, and system design. "
        "Designed and maintained distributed data ingestion pipelines processing millions of events daily."
    )
    candidate = CandidateProfile(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        name="Benchmark Candidate",
        headline="Principal Software Architect",
        total_experience_years=10.0,
        education={"degree": "Master of Science", "skills": ["Python", "FastAPI", "Kubernetes", "Kafka"]},
    )
    resume = Resume(
        id=uuid.uuid4(),
        candidate_id=candidate.id,
        extracted_text=resume_text,
        processing_status=ProcessingStatus.COMPLETED,
    )

    # Generate 20 distinct jobs to evaluate
    jobs = []
    for i in range(20):
        j = Job(
            id=uuid.uuid4(),
            title=f"Backend Engineer Level {i}",
            description=f"Job requirement description for engineering position {i} focusing on scalable architectures.",
            skills_weight=50,
            experience_weight=30,
            education_weight=10,
            semantic_weight=10,
            experience_min_years=float(i % 5 + 1),
            education_required="Bachelor",
            status=JobStatus.OPEN,
            employment_type="Full-time",
            work_arrangement="remote",
        )
        j.skills = [
            JobSkill(id=uuid.uuid4(), job_id=j.id, name="Python", required=True),
            JobSkill(id=uuid.uuid4(), job_id=j.id, name="FastAPI", required=True),
            JobSkill(id=uuid.uuid4(), job_id=j.id, name="Docker", required=False),
            JobSkill(id=uuid.uuid4(), job_id=j.id, name="Kafka", required=False),
        ]
        jobs.append(j)

    # 1. Unoptimized: re-extract on every job
    t0 = time.perf_counter()
    scores_unoptimized = []
    for j in jobs:
        res = engine.evaluate(job=j, candidate=candidate, resume=resume, weights=weights)
        scores_unoptimized.append(res["overall_score"])
    t_unoptimized = time.perf_counter() - t0

    # 2. Precomputed candidate data
    t1 = time.perf_counter()
    skill_evidence = taxonomy.extract_skill_evidence_from_text(resume_text)
    detected_skills_map = {s["canonical_name"].casefold(): s for s in skill_evidence["supported"]}
    unsupported_skills_map = {s["canonical_name"].casefold(): s for s in skill_evidence["unsupported"]}
    candidate_declared_skills = {"python", "fastapi", "kubernetes", "kafka"}
    valid_declared = {s for s in candidate_declared_skills if s not in unsupported_skills_map}
    all_candidate_skills = set(detected_skills_map.keys()).union(valid_declared)
    candidate_corpus = f"{candidate.name or ''} {candidate.headline or ''} {resume_text} {' '.join(all_candidate_skills)}"

    precomputed = {
        "detected_skills_map": detected_skills_map,
        "unsupported_skills_map": unsupported_skills_map,
        "all_candidate_skills": all_candidate_skills,
        "candidate_years_raw": candidate.total_experience_years,
        "candidate_degree": "Master of Science",
        "candidate_corpus": candidate_corpus,
    }

    scores_precomputed = []
    for j in jobs:
        res = engine.evaluate(job=j, candidate=candidate, resume=resume, weights=weights, precomputed_candidate_data=precomputed)
        scores_precomputed.append(res["overall_score"])
    t_precomputed = time.perf_counter() - t1

    assert scores_unoptimized == scores_precomputed, "Scores must be identical between optimized and unoptimized paths"
    assert t_precomputed < t_unoptimized, f"Expected precomputed time ({t_precomputed:.4f}s) < unoptimized time ({t_unoptimized:.4f}s)"

