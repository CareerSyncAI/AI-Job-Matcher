from __future__ import annotations

from uuid import uuid4

from app.models.entities import Application, CandidateProfile, Job, RecruiterProfile, Resume, User
from app.models.enums import JobStatus, ProcessingStatus, UserRole
from app.security.passwords import hash_password
from app.security.tokens import create_access_token
from app.services.evaluation import EvaluationService


def _auth_headers(user: User) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.role)
    return {"Authorization": f"Bearer {token}"}


def _create_user(db_session, role: UserRole, email: str | None = None) -> User:
    user = User(
        email=email or f"user_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=role,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


def test_cross_user_application_match_results_forbidden(client, db_session):
    """Verify Candidate A cannot access match results of Candidate B's application (returns 404)."""
    cand_a_user = _create_user(db_session, UserRole.CANDIDATE)
    cand_a = CandidateProfile(user_id=cand_a_user.id, email=cand_a_user.email, name="Candidate A")
    db_session.add(cand_a)

    cand_b_user = _create_user(db_session, UserRole.CANDIDATE)
    cand_b = CandidateProfile(user_id=cand_b_user.id, email=cand_b_user.email, name="Candidate B")
    db_session.add(cand_b)

    rec_user = _create_user(db_session, UserRole.RECRUITER)
    rec = RecruiterProfile(user_id=rec_user.id, organization_name="Tech Corp")
    db_session.add(rec)
    db_session.flush()

    job = Job(
        recruiter_id=rec.id,
        title="Software Engineer",
        employment_type="full_time",
        work_arrangement="remote",
        description="Python services",
        status=JobStatus.OPEN,
    )
    db_session.add(job)
    db_session.flush()

    resume_b = Resume(
        candidate_id=cand_b.id,
        original_filename="cand_b.pdf",
        storage_key=f"b_{uuid4().hex}.pdf",
        mime_type="application/pdf",
        byte_size=1024,
        sha256=uuid4().hex + uuid4().hex,
        processing_status=ProcessingStatus.COMPLETED,
        extracted_text="Python",
    )
    db_session.add(resume_b)
    db_session.flush()

    app_b = Application(job_id=job.id, candidate_id=cand_b.id, resume_id=resume_b.id)
    db_session.add(app_b)
    db_session.commit()

    # Candidate A requests Candidate B's match results
    resp = client.get(
        f"/api/v1/applications/{app_b.id}/match-results",
        headers=_auth_headers(cand_a_user),
    )
    assert resp.status_code == 404
    data = resp.json()
    assert data["error"]["code"] == "NOT_FOUND"
    assert data["error"]["message"] == "Application not found."


def test_candidate_cannot_view_draft_job(client, db_session):
    """Verify Candidate cannot view a job that is in DRAFT status."""
    cand_user = _create_user(db_session, UserRole.CANDIDATE)
    cand = CandidateProfile(user_id=cand_user.id, email=cand_user.email, name="Candidate")
    db_session.add(cand)

    rec_user = _create_user(db_session, UserRole.RECRUITER)
    rec = RecruiterProfile(user_id=rec_user.id, organization_name="Secret Corp")
    db_session.add(rec)
    db_session.flush()

    draft_job = Job(
        recruiter_id=rec.id,
        title="Unpublished Architecture Role",
        employment_type="full_time",
        work_arrangement="remote",
        description="Draft details",
        status=JobStatus.DRAFT,
    )
    db_session.add(draft_job)
    db_session.commit()

    resp = client.get(
        f"/api/v1/jobs/{draft_job.id}",
        headers=_auth_headers(cand_user),
    )
    assert resp.status_code == 404


def test_null_and_incomplete_ranking_attribution_serialization(db_session):
    """Verify CandidateCardDTO safely handles None ranking attribution without Pydantic validation error."""
    rec_user = _create_user(db_session, UserRole.RECRUITER)
    rec = RecruiterProfile(user_id=rec_user.id, organization_name="Enterprise")
    db_session.add(rec)
    db_session.flush()

    job = Job(
        recruiter_id=rec.id,
        title="Backend Engineer",
        employment_type="full_time",
        work_arrangement="remote",
        description="Python Developer",
        status=JobStatus.OPEN,
    )
    db_session.add(job)
    db_session.flush()

    cand_user = _create_user(db_session, UserRole.CANDIDATE)
    cand = CandidateProfile(
        user_id=cand_user.id,
        email=cand_user.email,
        name="Candidate with Nulls",
        education=None,
        total_experience_years=None,
    )
    db_session.add(cand)
    db_session.flush()

    resume = Resume(
        candidate_id=cand.id,
        original_filename="res.pdf",
        storage_key=f"res_{uuid4().hex}.pdf",
        mime_type="application/pdf",
        byte_size=1024,
        sha256=uuid4().hex + uuid4().hex,
        processing_status=ProcessingStatus.COMPLETED,
        extracted_text="Python",
    )
    db_session.add(resume)
    db_session.flush()

    app = Application(job_id=job.id, candidate_id=cand.id, resume_id=resume.id)
    db_session.add(app)
    db_session.commit()

    # Generate CandidateCardDTO
    card = EvaluationService.get_candidate_card(db_session, application=app, recruiter_id=rec.id)
    assert card.name == "Candidate with Nulls"
    assert card.education == "Degree"
    assert card.experienceYears == 0.0
    assert isinstance(card.matchedSkills, list)
    assert isinstance(card.missingSkills, list)
    assert isinstance(card.transferableSkills, list)
