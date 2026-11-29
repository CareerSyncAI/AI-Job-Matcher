from __future__ import annotations

from uuid import uuid4

from app.models.entities import (
    CandidateProfile,
    Job,
    JobSkill,
    RecruiterProfile,
    Resume,
    User,
)
from app.models.enums import JobStatus, ProcessingStatus, UserRole
from app.security.passwords import hash_password
from app.security.tokens import create_access_token


def _auth_headers(user: User) -> dict[str, str]:
    token, _ = create_access_token(user.id, user.role)
    return {"Authorization": f"Bearer {token}"}


def _create_user(db_session, role: UserRole) -> User:
    user = User(
        email=f"job_user_{uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass123!"),
        role=role,
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()
    return user


def test_public_open_jobs_search_and_filters(client, db_session):
    """Verify search by title/skill, location filter, and active status isolation in public open jobs."""
    rec_user = _create_user(db_session, UserRole.RECRUITER)
    rec = RecruiterProfile(user_id=rec_user.id, organization_name="Global Tech")
    db_session.add(rec)
    db_session.flush()

    job1 = Job(
        recruiter_id=rec.id,
        title="Senior Python Backend Engineer",
        department="Engineering",
        location="San Francisco, CA",
        employment_type="full_time",
        work_arrangement="remote",
        description="Build scalable FastAPI microservices",
        status=JobStatus.OPEN,
    )
    db_session.add(job1)
    db_session.flush()
    job1.skills = [
        JobSkill(name="Python", normalized_name="python", required=True),
        JobSkill(name="FastAPI", normalized_name="fastapi", required=True),
    ]

    job2 = Job(
        recruiter_id=rec.id,
        title="Junior Frontend Developer",
        department="Product",
        location="New York, NY",
        employment_type="full_time",
        work_arrangement="onsite",
        description="React and TypeScript UI development",
        status=JobStatus.OPEN,
    )
    db_session.add(job2)
    db_session.flush()
    job2.skills = [
        JobSkill(name="React", normalized_name="react", required=True),
        JobSkill(name="TypeScript", normalized_name="typescript", required=True),
    ]

    job_draft = Job(
        recruiter_id=rec.id,
        title="Secret Unreleased Role",
        department="R&D",
        location="Remote",
        employment_type="contract",
        work_arrangement="remote",
        description="Draft role not open yet",
        status=JobStatus.DRAFT,
    )
    db_session.add(job_draft)
    db_session.commit()

    # 1. Open directory returns only OPEN jobs
    res = client.get("/api/v1/jobs/public/open")
    assert res.status_code == 200
    data = res.json()
    job_ids = [j["id"] for j in data]
    assert str(job1.id) in job_ids
    assert str(job2.id) in job_ids
    assert str(job_draft.id) not in job_ids

    # 2. Search query matches title / skills
    res_search = client.get("/api/v1/jobs/public/open?q=Python")
    assert res_search.status_code == 200
    search_ids = [j["id"] for j in res_search.json()]
    assert str(job1.id) in search_ids
    assert str(job2.id) not in search_ids

    # 3. Location filter
    res_loc = client.get("/api/v1/jobs/public/open?location=San+Francisco")
    assert res_loc.status_code == 200
    loc_ids = [j["id"] for j in res_loc.json()]
    assert str(job1.id) in loc_ids
    assert str(job2.id) not in loc_ids

    # 4. Work arrangement filter
    res_arr = client.get("/api/v1/jobs/public/open?work_arrangement=remote")
    assert res_arr.status_code == 200
    arr_ids = [j["id"] for j in res_arr.json()]
    assert str(job1.id) in arr_ids
    assert str(job2.id) not in arr_ids

    # 5. Pagination
    res_page = client.get("/api/v1/jobs/public/open?limit=1&skip=0")
    assert res_page.status_code == 200
    assert len(res_page.json()) == 1


def test_candidate_job_recommendations(client, db_session):
    """Verify authenticated candidates receive recommendations ranked by resume relevance."""
    rec_user = _create_user(db_session, UserRole.RECRUITER)
    rec = RecruiterProfile(user_id=rec_user.id, organization_name="Hiring Org")
    db_session.add(rec)

    cand_user = _create_user(db_session, UserRole.CANDIDATE)
    cand = CandidateProfile(user_id=cand_user.id, email=cand_user.email, name="AI Engineer")
    db_session.add(cand)
    db_session.flush()

    resume = Resume(
        candidate_id=cand.id,
        original_filename="ai_resume.pdf",
        storage_key=f"k_{uuid4().hex}.pdf",
        mime_type="application/pdf",
        byte_size=1024,
        sha256="c" * 64,
        processing_status=ProcessingStatus.COMPLETED,
        extracted_text="Experienced engineer who built deep learning models using PyTorch, Python, and SQL.",
    )
    db_session.add(resume)

    job_ml = Job(
        recruiter_id=rec.id,
        title="Machine Learning Engineer",
        employment_type="full_time",
        work_arrangement="remote",
        description="PyTorch and Python deep learning systems",
        status=JobStatus.OPEN,
    )
    db_session.add(job_ml)
    db_session.flush()
    job_ml.skills = [
        JobSkill(name="PyTorch", normalized_name="pytorch", required=True),
        JobSkill(name="Python", normalized_name="python", required=True),
    ]

    job_sales = Job(
        recruiter_id=rec.id,
        title="Sales Executive",
        employment_type="full_time",
        work_arrangement="remote",
        description="Cold calling and client outreach",
        status=JobStatus.OPEN,
    )
    db_session.add(job_sales)
    db_session.flush()
    job_sales.skills = [
        JobSkill(name="Cold Calling", normalized_name="cold calling", required=True),
    ]
    db_session.commit()

    headers = _auth_headers(cand_user)
    res = client.get("/api/v1/jobs/recommendations", headers=headers)
    assert res.status_code == 200
    recs = res.json()
    assert len(recs) >= 1
    # Machine Learning Engineer should be ranked #1 for a PyTorch candidate
    assert recs[0]["id"] == str(job_ml.id)
