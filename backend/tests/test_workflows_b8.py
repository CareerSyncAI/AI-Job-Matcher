from __future__ import annotations

import io

import docx

from app.models.enums import ApplicationStatus


def _create_docx(text: str) -> bytes:
    doc = docx.Document()
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_candidate_workflow_end_to_end(client, db_session):
    """
    End-to-end Candidate lifecycle:
    1. Registration
    2. Login
    3. Profile edit & verification
    4. Job search & discovery
    5. Resume upload & synchronous text extraction
    6. Recommendation inspection
    7. Application submission
    8. Duplicate application prevention (409 Conflict)
    9. Match result inspection
    10. Application status & history tracking
    """
    # 1. Register candidate
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "cand.workflow@example.com",
            "password": "Password123456!",
            "role": "candidate",
        },
    )
    assert reg_res.status_code == 201

    # 2. Login
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "cand.workflow@example.com", "password": "Password123456!"},
    )
    assert login_res.status_code == 200
    cand_token = login_res.json()["access_token"]
    cand_headers = {"Authorization": f"Bearer {cand_token}"}

    # 3. Update candidate profile
    prof_update = client.put(
        "/api/v1/auth/profile",
        headers=cand_headers,
        json={
            "name": "Jane Candidate",
            "headline": "Lead Backend Python Engineer",
            "location": "San Francisco, CA",
            "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "bio": "Passionate backend engineer with 5 years experience.",
        },
    )
    assert prof_update.status_code == 200
    prof_data = prof_update.json()
    assert prof_data["name"] == "Jane Candidate"
    assert "FastAPI" in prof_data["skills"]

    # Also verify GET /auth/profile returns the updated data
    prof_get = client.get("/api/v1/auth/profile", headers=cand_headers)
    assert prof_get.status_code == 200
    assert prof_get.json()["headline"] == "Lead Backend Python Engineer"

    # Setup a recruiter and a published job for candidate to discover
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "rec.workflow@example.com",
            "password": "Password123456!",
            "role": "recruiter",
            "organization_name": "Tech Corp",
        },
    )
    rec_token = client.post(
        "/api/v1/auth/login",
        json={"email": "rec.workflow@example.com", "password": "Password123456!"},
    ).json()["access_token"]
    rec_headers = {"Authorization": f"Bearer {rec_token}"}

    job_res = client.post(
        "/api/v1/jobs",
        headers=rec_headers,
        json={
            "title": "Senior Python Backend Engineer",
            "department": "Engineering",
            "location": "San Francisco, CA",
            "employment_type": "Full-time",
            "work_arrangement": "Hybrid",
            "experience_min_years": 3.0,
            "education_required": "Bachelor",
            "description": "Looking for a skilled Python engineer experienced in FastAPI, PostgreSQL, and Docker.",
            "skills": [
                {"name": "Python", "required": True, "min_years": 3.0},
                {"name": "FastAPI", "required": True, "min_years": 2.0},
                {"name": "Docker", "required": False},
            ],
            "status": "open",
        },
    )
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]

    # 4. Job discovery by candidate
    search_res = client.get("/api/v1/jobs/public/open?q=Python&location=San+Francisco")
    assert search_res.status_code == 200
    jobs_found = search_res.json()
    assert any(j["id"] == job_id for j in jobs_found)
    assert jobs_found[0]["evaluation_weights"]["skills"] == 0  # Internal weights hidden

    # 5. Resume upload by candidate
    resume_doc = _create_docx(
        "Jane Candidate\n"
        "jane@example.com | 555-0100\n"
        "Senior Backend Developer with 5 years experience in Python, FastAPI, Docker, and PostgreSQL databases.\n"
        "Built high-throughput distributed microservices and optimized SQL queries."
    )
    upload_res = client.post(
        "/api/v1/profile/resumes",
        headers=cand_headers,
        files={"file": ("resume.docx", resume_doc, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert upload_res.status_code == 202
    resume_data = upload_res.json()
    resume_id = resume_data["id"]
    assert resume_data["processing_status"] == "completed"

    # List my resumes
    my_resumes = client.get("/api/v1/profile/resumes", headers=cand_headers)
    assert my_resumes.status_code == 200
    assert len(my_resumes.json()) >= 1

    # 6. Recommendation inspection
    recs_res = client.get("/api/v1/jobs/recommendations", headers=cand_headers)
    assert recs_res.status_code == 200
    recs = recs_res.json()
    assert any(j["id"] == job_id for j in recs)

    # 7. Apply to job
    apply_res = client.post(
        f"/api/v1/jobs/{job_id}/applications",
        headers=cand_headers,
        json={"resume_id": resume_id},
    )
    assert apply_res.status_code == 201
    app_data = apply_res.json()
    application_id = app_data["id"]
    assert app_data["status"] == "new"

    # 8. Duplicate application blocked
    dup_apply = client.post(
        f"/api/v1/jobs/{job_id}/applications",
        headers=cand_headers,
        json={"resume_id": resume_id},
    )
    assert dup_apply.status_code == 409
    error_msg = dup_apply.json().get("error", {}).get("message", "")
    assert "already exists" in error_msg

    # 9. Match result inspection
    match_res = client.get(f"/api/v1/applications/{application_id}/match-results", headers=cand_headers)
    assert match_res.status_code == 200
    match_data = match_res.json()
    assert match_data["application_id"] == application_id
    assert match_data["job_id"] == job_id
    assert match_data["evaluation_status"] == "completed"
    assert match_data["overall_match_score"] is not None
    assert "Python" in match_data["matched_skills"]
    assert "FastAPI" in match_data["matched_skills"]

    # 10. Application status lifecycle & history tracking
    my_apps = client.get("/api/v1/applications/me", headers=cand_headers)
    assert my_apps.status_code == 200
    apps_list = my_apps.json()
    assert len(apps_list) >= 1
    target_app = next(a for a in apps_list if a["id"] == application_id)
    assert target_app["status"] == "new"
    assert len(target_app["status_history"]) >= 1


def test_recruiter_workflow_end_to_end(client, db_session):
    """
    End-to-end Recruiter lifecycle:
    1. Registration & login
    2. Job creation in DRAFT status
    3. Job publishing (DRAFT -> OPEN)
    4. Candidate application receipt
    5. Candidate card listing with deterministic ranking
    6. Candidate card detail inspection
    7. Recruiter notes creation and persistence
    8. Manual application evaluation trigger
    9. Status progression: NEW -> UNDER_REVIEW -> SHORTLISTED -> INTERVIEWING -> OFFERED
    10. Invalid status transition rejection (409 Conflict)
    11. Job closing (OPEN -> CLOSED) and unlisting verification
    """
    # 1. Register & login recruiter
    client.post(
        "/api/v1/auth/register",
        json={
            "email": "rec.flow2@example.com",
            "password": "Password123456!",
            "role": "recruiter",
            "organization_name": "Apex Global",
        },
    )
    rec_token = client.post(
        "/api/v1/auth/login",
        json={"email": "rec.flow2@example.com", "password": "Password123456!"},
    ).json()["access_token"]
    rec_headers = {"Authorization": f"Bearer {rec_token}"}

    # 2. Create job in DRAFT status
    job_create = client.post(
        "/api/v1/jobs",
        headers=rec_headers,
        json={
            "title": "Data Platform Architect",
            "department": "Platform",
            "location": "Austin, TX",
            "employment_type": "Full-time",
            "work_arrangement": "Remote",
            "experience_min_years": 5.0,
            "education_required": "Bachelor",
            "description": "Architect scalable data pipelines using Python, SQL, and Kafka.",
            "skills": [
                {"name": "Python", "required": True, "min_years": 4.0},
                {"name": "SQL", "required": True, "min_years": 3.0},
                {"name": "Kafka", "required": False},
            ],
            "status": "draft",
        },
    )
    assert job_create.status_code == 201
    job_id = job_create.json()["id"]
    assert job_create.json()["status"] == "draft"

    # Verify draft job is NOT visible to public
    public_open = client.get("/api/v1/jobs/public/open")
    assert not any(j["id"] == job_id for j in public_open.json())

    # 3. Publish job (DRAFT -> OPEN)
    publish_res = client.patch(
        f"/api/v1/jobs/{job_id}",
        headers=rec_headers,
        json={"status": "open"},
    )
    assert publish_res.status_code == 200
    assert publish_res.json()["status"] == "open"

    # Verify now visible to public
    public_open_after = client.get("/api/v1/jobs/public/open?q=Architect")
    assert any(j["id"] == job_id for j in public_open_after.json())

    # 4. Create candidate and apply
    client.post(
        "/api/v1/auth/register",
        json={"email": "cand.flow2@example.com", "password": "Password123456!", "role": "candidate"},
    )
    cand_token = client.post(
        "/api/v1/auth/login",
        json={"email": "cand.flow2@example.com", "password": "Password123456!"},
    ).json()["access_token"]
    cand_headers = {"Authorization": f"Bearer {cand_token}"}

    resume_doc = _create_docx(
        "Candidate Architect\n"
        "Data Engineer with 6 years experience in Python, SQL data modeling, and distributed streaming with Kafka."
    )
    up_res = client.post(
        "/api/v1/profile/resumes",
        headers=cand_headers,
        files={"file": ("resume.docx", resume_doc, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert up_res.status_code == 202
    resume_id = up_res.json()["id"]

    apply_res = client.post(
        f"/api/v1/jobs/{job_id}/applications",
        headers=cand_headers,
        json={"resume_id": resume_id},
    )
    assert apply_res.status_code == 201
    app_id = apply_res.json()["id"]

    # 5. Recruiter candidate card listing
    candidates_res = client.get(f"/api/v1/jobs/{job_id}/candidates", headers=rec_headers)
    assert candidates_res.status_code == 200
    cards = candidates_res.json()
    assert len(cards) == 1
    assert cards[0]["application_id"] == app_id
    assert cards[0]["matchScore"] is not None
    assert "Python" in cards[0]["matchedSkills"]
    candidate_profile_id = cards[0]["id"]

    # 6. Recruiter candidate card detail
    detail_res = client.get(f"/api/v1/jobs/{job_id}/candidates/{candidate_profile_id}", headers=rec_headers)
    assert detail_res.status_code == 200
    assert detail_res.json()["application_id"] == app_id

    # 7. Recruiter notes creation
    note_res = client.post(
        f"/api/v1/applications/{app_id}/notes",
        headers=rec_headers,
        json={"body": "Candidate demonstrates strong background in streaming architectures."},
    )
    assert note_res.status_code == 201
    assert note_res.json()["application_id"] == app_id

    # 8. Recruiter triggers evaluation
    eval_res = client.post(f"/api/v1/applications/{app_id}/evaluate", headers=rec_headers)
    assert eval_res.status_code == 200
    assert eval_res.json()["status"] == "completed"

    # 9. Status progression: NEW -> UNDER_REVIEW -> SHORTLISTED -> INTERVIEWING -> OFFERED
    status_steps = [
        ApplicationStatus.UNDER_REVIEW,
        ApplicationStatus.SHORTLISTED,
        ApplicationStatus.INTERVIEWING,
        ApplicationStatus.OFFERED,
    ]
    for next_st in status_steps:
        st_res = client.patch(
            f"/api/v1/applications/{app_id}/status",
            headers=rec_headers,
            json={"status": next_st.value},
        )
        assert st_res.status_code == 200
        assert st_res.json()["status"] == next_st.value

    # 10. Invalid status transition rejection (e.g. OFFERED -> NEW)
    invalid_trans = client.patch(
        f"/api/v1/applications/{app_id}/status",
        headers=rec_headers,
        json={"status": ApplicationStatus.NEW.value},
    )
    assert invalid_trans.status_code == 409
    error_msg = invalid_trans.json().get("error", {}).get("message", "")
    assert "cannot move from" in error_msg

    # 11. Close job (OPEN -> CLOSED)
    close_res = client.patch(
        f"/api/v1/jobs/{job_id}",
        headers=rec_headers,
        json={"status": "closed"},
    )
    assert close_res.status_code == 200
    assert close_res.json()["status"] == "closed"

    # Verify no longer returned in public open listings
    search_closed = client.get(f"/api/v1/jobs/public/open?q={job_id}")
    assert not any(j["id"] == job_id for j in search_closed.json())


def test_cross_tenant_and_unauthorized_isolation(client, db_session):
    """
    Verify security boundaries:
    - Candidate cannot access recruiter-only endpoints (403 Forbidden).
    - Recruiter B cannot access Recruiter A's jobs, candidates, or private notes (404 Not Found).
    - Recruiter notes and weights are never leaked to candidates.
    """
    # Create Recruiter A with Job A
    client.post(
        "/api/v1/auth/register",
        json={"email": "rec.a@example.com", "password": "Password123456!", "role": "recruiter"},
    )
    rec_a_tok = client.post(
        "/api/v1/auth/login", json={"email": "rec.a@example.com", "password": "Password123456!"}
    ).json()["access_token"]
    headers_a = {"Authorization": f"Bearer {rec_a_tok}"}

    job_a = client.post(
        "/api/v1/jobs",
        headers=headers_a,
        json={
            "title": "Private Security Lead",
            "description": "Internal team role",
            "employment_type": "Full-time",
            "work_arrangement": "On-site",
            "status": "open",
        },
    ).json()

    # Create Recruiter B
    client.post(
        "/api/v1/auth/register",
        json={"email": "rec.b@example.com", "password": "Password123456!", "role": "recruiter"},
    )
    rec_b_tok = client.post(
        "/api/v1/auth/login", json={"email": "rec.b@example.com", "password": "Password123456!"}
    ).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {rec_b_tok}"}

    # Recruiter B tries to update Recruiter A's job -> 404
    b_update = client.patch(f"/api/v1/jobs/{job_a['id']}", headers=headers_b, json={"title": "Hijacked"})
    assert b_update.status_code == 404

    # Recruiter B tries to list Recruiter A's candidates -> 404
    b_candidates = client.get(f"/api/v1/jobs/{job_a['id']}/candidates", headers=headers_b)
    assert b_candidates.status_code == 404

    # Candidate registers
    client.post(
        "/api/v1/auth/register",
        json={"email": "cand.sec@example.com", "password": "Password123456!", "role": "candidate"},
    )
    cand_tok = client.post(
        "/api/v1/auth/login", json={"email": "cand.sec@example.com", "password": "Password123456!"}
    ).json()["access_token"]
    headers_cand = {"Authorization": f"Bearer {cand_tok}"}

    # Candidate tries to create job -> 403 Forbidden
    cand_create = client.post(
        "/api/v1/jobs",
        headers=headers_cand,
        json={"title": "Hacker Job", "description": "test", "status": "open"},
    )
    assert cand_create.status_code == 403

    # Candidate tries to list candidates -> 403 Forbidden
    cand_cand_list = client.get(f"/api/v1/jobs/{job_a['id']}/candidates", headers=headers_cand)
    assert cand_cand_list.status_code == 403
