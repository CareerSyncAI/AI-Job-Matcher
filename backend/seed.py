from __future__ import annotations

import hashlib
import os
import re
from uuid import uuid4

# Set deterministic fallback environment variables before application imports
os.environ.setdefault("CAREERSYNC_JWT_SECRET", "seed_dev_secret_key_at_least_32_bytes_long!!")
os.environ.setdefault("CAREERSYNC_ENVIRONMENT", "development")

from sqlalchemy import text

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import SessionLocal, engine


def _sanitize_db_url(url: str) -> str:
    """Mask credentials in database URL for safe diagnostic logging."""
    return re.sub(r"://([^:@]+):([^@]+)@", r"://\1:***@", url)


def verify_and_get_db_target() -> str:
    settings = get_settings()
    target_url = settings.database_url
    sanitized = _sanitize_db_url(target_url)

    # Strictly verify connectivity. Refuse arbitrary fallback to unintended database files.
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        raise RuntimeError(
            f"Configured database ({sanitized}) is unreachable: {exc}. "
            "Refusing to write demonstration data to arbitrary fallback or unconfigured location."
        ) from exc

    return sanitized
from app.models.entities import (
    Application,
    CandidateProfile,
    Job,
    JobSkill,
    RecruiterNote,
    RecruiterProfile,
    Resume,
    User,
)
from app.models.enums import ApplicationStatus, JobStatus, ProcessingStatus, UserRole
from app.security.passwords import hash_password
from app.services.application_status import record_application_status_change
from app.services.evaluation import EvaluationService


def seed_database() -> None:
    sanitized_url = verify_and_get_db_target()
    print(f"[*] Verified target database: {sanitized_url}")
    print("[*] Seeding CareerSync AI database with deterministic demo data...")

    # Ensure tables exist in development / test environments
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    password_hash = hash_password("Password123456!")

    # 1. Recruiters across Multiple Domains
    recruiters_data = [
        {
            "email": "recruiter.sarah@careersync.dev",
            "org": "Aurora Intelligence",
        },
        {
            "email": "recruiter.marcus@careersync.dev",
            "org": "Nexus Infrastructure Labs",
        },
        {
            "email": "recruiter.aris@careersync.dev",
            "org": "BioHealth Analytics",
        },
    ]

    recruiters: dict[str, RecruiterProfile] = {}
    for r in recruiters_data:
        user = db.query(User).filter(User.email == r["email"]).first()
        if not user:
            user = User(email=r["email"], password_hash=password_hash, role=UserRole.RECRUITER)
            db.add(user)
            db.flush()
            profile = RecruiterProfile(user_id=user.id, organization_name=r["org"])
            db.add(profile)
            db.flush()
        else:
            profile = db.query(RecruiterProfile).filter(RecruiterProfile.user_id == user.id).first()
            if not profile:
                profile = RecruiterProfile(user_id=user.id, organization_name=r["org"])
                db.add(profile)
                db.flush()
        recruiters[r["email"]] = profile

    sarah = recruiters["recruiter.sarah@careersync.dev"]
    marcus = recruiters["recruiter.marcus@careersync.dev"]
    aris = recruiters["recruiter.aris@careersync.dev"]

    # 2. Multi-Domain Requisitions
    jobs_data = [
        {
            "recruiter_id": sarah.id,
            "title": "Senior Frontend Engineer",
            "department": "Product Engineering",
            "location": "San Francisco, CA (Hybrid)",
            "employment_type": "Full-time",
            "work_arrangement": "Hybrid",
            "experience_min_years": 5.0,
            "education_required": "Bachelor",
            "description": "Lead modern client architecture, optimize Next.js App Router performance, and develop accessible UI components using React, TypeScript, and Tailwind CSS.",
            "skills_weight": 35,
            "experience_weight": 35,
            "education_weight": 15,
            "semantic_weight": 15,
            "skills": [
                {"name": "React", "required": True, "min_years": 4.0},
                {"name": "TypeScript", "required": True, "min_years": 3.0},
                {"name": "Next.js", "required": True, "min_years": 2.0},
                {"name": "Tailwind CSS", "required": False, "min_years": 2.0},
            ],
        },
        {
            "recruiter_id": sarah.id,
            "title": "Staff AI Platform Engineer",
            "department": "AI Core Team",
            "location": "Remote (US/Canada)",
            "employment_type": "Full-time",
            "work_arrangement": "Remote",
            "experience_min_years": 6.0,
            "education_required": "Master",
            "description": "Design high-throughput vector search pipelines, background workers, and integrate local embedding microservices with PostgreSQL pgvector.",
            "skills_weight": 40,
            "experience_weight": 30,
            "education_weight": 15,
            "semantic_weight": 15,
            "skills": [
                {"name": "Python", "required": True, "min_years": 5.0},
                {"name": "FastAPI", "required": True, "min_years": 3.0},
                {"name": "PyTorch", "required": True, "min_years": 2.0},
                {"name": "Docker", "required": False, "min_years": 2.0},
            ],
        },
        {
            "recruiter_id": marcus.id,
            "title": "Lead DevOps Architect",
            "department": "Infrastructure",
            "location": "Austin, TX (On-site)",
            "employment_type": "Full-time",
            "work_arrangement": "On-site",
            "experience_min_years": 7.0,
            "education_required": "Bachelor",
            "description": "Architect container orchestration, infrastructure-as-code, and automated zero-downtime deployment pipelines using AWS, Docker, and Kubernetes.",
            "skills_weight": 35,
            "experience_weight": 35,
            "education_weight": 15,
            "semantic_weight": 15,
            "skills": [
                {"name": "Kubernetes", "required": True, "min_years": 4.0},
                {"name": "Docker", "required": True, "min_years": 5.0},
                {"name": "AWS", "required": True, "min_years": 4.0},
                {"name": "Python", "required": False, "min_years": 2.0},
            ],
        },
        {
            "recruiter_id": aris.id,
            "title": "Clinical Informatics Data Analyst",
            "department": "Clinical Data Operations",
            "location": "Boston, MA (Hybrid)",
            "employment_type": "Full-time",
            "work_arrangement": "Hybrid",
            "experience_min_years": 3.0,
            "education_required": "Bachelor",
            "description": "Analyze clinical EHR datasets, extract patient cohort metrics, and maintain data pipelines using Python, SQL, and healthcare ontology standards.",
            "skills_weight": 40,
            "experience_weight": 30,
            "education_weight": 15,
            "semantic_weight": 15,
            "skills": [
                {"name": "Python", "required": True, "min_years": 3.0},
                {"name": "SQL", "required": True, "min_years": 3.0},
                {"name": "EHR", "required": True, "min_years": 2.0},
                {"name": "Healthcare Data", "required": False, "min_years": 1.0},
            ],
        },
    ]

    jobs: dict[str, Job] = {}
    for jd in jobs_data:
        job = db.query(Job).filter(Job.title == jd["title"], Job.recruiter_id == jd["recruiter_id"]).first()
        if not job:
            job = Job(
                recruiter_id=jd["recruiter_id"],
                title=jd["title"],
                department=jd["department"],
                location=jd["location"],
                employment_type=jd["employment_type"],
                work_arrangement=jd["work_arrangement"],
                experience_min_years=jd["experience_min_years"],
                education_required=jd["education_required"],
                description=jd["description"],
                status=JobStatus.OPEN,
                skills_weight=jd["skills_weight"],
                experience_weight=jd["experience_weight"],
                education_weight=jd["education_weight"],
                semantic_weight=jd["semantic_weight"],
            )
            for s in jd["skills"]:
                job.skills.append(
                    JobSkill(
                        name=s["name"],
                        normalized_name=s["name"].casefold(),
                        required=s["required"],
                        min_years=s.get("min_years"),
                    )
                )
            db.add(job)
            db.flush()
        jobs[jd["title"]] = job

    # 3. 12 Diverse Candidates across Experience Tiers (Fresher, Mid, Staff)
    candidates_data = [
        # Frontend Domain
        {
            "email": "alice.vance@example.com",
            "name": "Alice Vance",
            "headline": "Senior Frontend Engineer",
            "location": "San Jose, CA",
            "experience": 6.5,
            "degree": "Bachelor",
            "skills": ["React", "TypeScript", "Next.js", "Tailwind CSS"],
            "resume_text": "Senior Frontend Engineer with 6.5 years experience in React, TypeScript, Next.js, and Tailwind CSS. Built high-traffic web applications with complex state management.",
            "target_job": "Senior Frontend Engineer",
            "target_status": ApplicationStatus.OFFERED,
        },
        {
            "email": "bob.miller@example.com",
            "name": "Bob Miller",
            "headline": "React Web Developer",
            "location": "San Francisco, CA",
            "experience": 4.0,
            "degree": "Bachelor",
            "skills": ["React", "TypeScript"],
            "resume_text": "React Developer with 4 years experience creating responsive UI components in React and TypeScript. Familiar with CSS utility frameworks and modern bundlers.",
            "target_job": "Senior Frontend Engineer",
            "target_status": ApplicationStatus.SHORTLISTED,
        },
        {
            "email": "clara.chen@example.com",
            "name": "Clara Chen",
            "headline": "Junior Frontend Developer",
            "location": "Oakland, CA",
            "experience": 1.5,
            "degree": "Bachelor",
            "skills": ["JavaScript", "HTML", "CSS"],
            "resume_text": "Junior Frontend Developer with 1.5 years experience in HTML, CSS, JavaScript, and basic React web forms. Eager to master TypeScript and modern frontend frameworks.",
            "target_job": "Senior Frontend Engineer",
            "target_status": ApplicationStatus.NEW,
        },
        # AI / ML Platform Domain
        {
            "email": "david.ross@example.com",
            "name": "David Ross",
            "headline": "Senior Machine Learning Architect",
            "location": "Seattle, WA",
            "experience": 8.0,
            "degree": "Master",
            "skills": ["Python", "FastAPI", "PyTorch", "Docker"],
            "resume_text": "Senior ML Architect with 8 years of Python backend experience. Specialized in FastAPI microservices, PyTorch neural architectures, and Docker deployments at scale.",
            "target_job": "Staff AI Platform Engineer",
            "target_status": ApplicationStatus.SHORTLISTED,
        },
        {
            "email": "elena.rostova@example.com",
            "name": "Elena Rostova",
            "headline": "Backend Python Developer",
            "location": "Austin, TX",
            "experience": 4.5,
            "degree": "Bachelor",
            "skills": ["Python", "FastAPI"],
            "resume_text": "Backend Engineer with 4.5 years experience in Python and FastAPI REST API development. Strong relational database design, caching, and background workers.",
            "target_job": "Staff AI Platform Engineer",
            "target_status": ApplicationStatus.UNDER_REVIEW,
        },
        {
            "email": "faisal.khan@example.com",
            "name": "Faisal Khan",
            "headline": "Data Analyst & Junior Python Dev",
            "location": "Chicago, IL",
            "experience": 2.0,
            "degree": "Bachelor",
            "skills": ["Python", "SQL"],
            "resume_text": "Data analyst with 2 years of Python scripting and SQL queries. Looking to transition into software engineering and platform engineering.",
            "target_job": "Staff AI Platform Engineer",
            "target_status": ApplicationStatus.REJECTED,
        },
        # Cloud / DevOps Domain
        {
            "email": "grace.hopper@example.com",
            "name": "Grace Hopper",
            "headline": "Principal Cloud Infrastructure Architect",
            "location": "Austin, TX",
            "experience": 9.0,
            "degree": "Master",
            "skills": ["Kubernetes", "Docker", "AWS", "Python"],
            "resume_text": "Principal Infrastructure Architect with 9 years designing enterprise Kubernetes clusters, Docker container platforms, and multi-region AWS cloud systems.",
            "target_job": "Lead DevOps Architect",
            "target_status": ApplicationStatus.OFFERED,
        },
        {
            "email": "henry.zhao@example.com",
            "name": "Henry Zhao",
            "headline": "Site Reliability Engineer",
            "location": "Dallas, TX",
            "experience": 5.0,
            "degree": "Bachelor",
            "skills": ["Docker", "AWS", "Linux"],
            "resume_text": "SRE with 5 years experience in Docker containerization, AWS operations, and Linux system engineering. Experienced with monitoring and incident management.",
            "target_job": "Lead DevOps Architect",
            "target_status": ApplicationStatus.UNDER_REVIEW,
        },
        {
            "email": "isabella.moretti@example.com",
            "name": "Isabella Moretti",
            "headline": "Junior DevOps Engineer",
            "location": "Houston, TX",
            "experience": 2.0,
            "degree": "Bachelor",
            "skills": ["Docker"],
            "resume_text": "Junior DevOps Engineer with 2 years maintaining Docker containers and basic CI/CD GitHub workflows. Currently studying for AWS certifications.",
            "target_job": "Lead DevOps Architect",
            "target_status": ApplicationStatus.NEW,
        },
        {
            "email": "jonathan.taylor@example.com",
            "name": "Jonathan Taylor",
            "headline": "Systems Administrator",
            "location": "Austin, TX",
            "experience": 7.0,
            "degree": "Bachelor",
            "skills": ["Linux", "Bash"],
            "resume_text": "Systems Administrator with 7 years administering on-premise Linux hardware and writing bash scripts. Minimal experience with public cloud or containers.",
            "target_job": "Lead DevOps Architect",
            "target_status": ApplicationStatus.REJECTED,
        },
        # Healthcare Data Informatics Domain
        {
            "email": "maya.lin@example.com",
            "name": "Dr. Maya Lin",
            "headline": "Senior Healthcare Informatics Specialist",
            "location": "Boston, MA",
            "experience": 5.5,
            "degree": "Master",
            "skills": ["Python", "SQL", "EHR", "Healthcare Data"],
            "resume_text": "Clinical Data Specialist with 5.5 years experience querying EHR electronic health records, writing clinical Python analytical pipelines, and optimizing SQL queries.",
            "target_job": "Clinical Informatics Data Analyst",
            "target_status": ApplicationStatus.SHORTLISTED,
        },
        {
            "email": "kevin.patel@example.com",
            "name": "Kevin Patel",
            "headline": "Junior Healthcare Data Analyst",
            "location": "Cambridge, MA",
            "experience": 1.5,
            "degree": "Bachelor",
            "skills": ["SQL", "Python"],
            "resume_text": "Junior Health Data Analyst with 1.5 years experience in SQL database reporting and basic Python data processing. Looking to expand into clinical EHR analytics.",
            "target_job": "Clinical Informatics Data Analyst",
            "target_status": ApplicationStatus.NEW,
        },
    ]

    candidates: dict[str, CandidateProfile] = {}
    for cd in candidates_data:
        user = db.query(User).filter(User.email == cd["email"]).first()
        if not user:
            user = User(email=cd["email"], password_hash=password_hash, role=UserRole.CANDIDATE)
            db.add(user)
            db.flush()
            candidate = CandidateProfile(
                user_id=user.id,
                email=cd["email"],
                name=cd["name"],
                headline=cd["headline"],
                location=cd["location"],
                total_experience_years=cd["experience"],
                education={"degree": cd["degree"], "skills": cd["skills"]},
            )
            db.add(candidate)
            db.flush()
        else:
            candidate = db.query(CandidateProfile).filter(CandidateProfile.user_id == user.id).first()
            if not candidate:
                candidate = CandidateProfile(
                    user_id=user.id,
                    email=cd["email"],
                    name=cd["name"],
                    headline=cd["headline"],
                    location=cd["location"],
                    total_experience_years=cd["experience"],
                    education={"degree": cd["degree"], "skills": cd["skills"]},
                )
                db.add(candidate)
                db.flush()
        candidates[cd["email"]] = candidate

    # 4. Resumes, Applications, Status Transitions, and Evaluations
    eval_service = EvaluationService()

    for cd in candidates_data:
        job = jobs[cd["target_job"]]
        cand = candidates[cd["email"]]
        resume_text = cd["resume_text"]
        target_status = cd["target_status"]

        # Check existing application
        existing_app = (
            db.query(Application)
            .filter(Application.job_id == job.id, Application.candidate_id == cand.id)
            .first()
        )
        if not existing_app:
            # Create Resume
            digest = hashlib.sha256(resume_text.encode("utf-8")).hexdigest()
            resume = (
                db.query(Resume)
                .filter(Resume.candidate_id == cand.id, Resume.sha256 == digest)
                .first()
            )
            if not resume:
                resume = Resume(
                    id=uuid4(),
                    candidate_id=cand.id,
                    ingestion_job_id=job.id,
                    original_filename=f"{cand.name.lower().replace(' ', '_')}_resume.pdf",
                    storage_key=f"seeded_{cand.id}_{digest[:8]}.pdf",
                    mime_type="application/pdf",
                    byte_size=len(resume_text),
                    sha256=digest,
                    processing_status=ProcessingStatus.COMPLETED,
                    extracted_text=resume_text,
                )
                db.add(resume)
                db.flush()

            # Create Application
            app = Application(
                job_id=job.id,
                candidate_id=cand.id,
                resume_id=resume.id,
                status=ApplicationStatus.NEW,
            )
            db.add(app)
            db.flush()
            record_application_status_change(
                db,
                app,
                from_status=None,
                to_status=ApplicationStatus.NEW,
                changed_by_user_id=cand.user_id,
            )

            # Advance status progression to target_status if applicable
            recruiter_user = db.get(RecruiterProfile, job.recruiter_id)
            actor_id = recruiter_user.user_id if recruiter_user else None

            if target_status == ApplicationStatus.UNDER_REVIEW:
                record_application_status_change(db, app, from_status=ApplicationStatus.NEW, to_status=ApplicationStatus.UNDER_REVIEW, changed_by_user_id=actor_id)
            elif target_status == ApplicationStatus.SHORTLISTED:
                record_application_status_change(db, app, from_status=ApplicationStatus.NEW, to_status=ApplicationStatus.UNDER_REVIEW, changed_by_user_id=actor_id)
                record_application_status_change(db, app, from_status=ApplicationStatus.UNDER_REVIEW, to_status=ApplicationStatus.SHORTLISTED, changed_by_user_id=actor_id)
            elif target_status == ApplicationStatus.OFFERED:
                record_application_status_change(db, app, from_status=ApplicationStatus.NEW, to_status=ApplicationStatus.UNDER_REVIEW, changed_by_user_id=actor_id)
                record_application_status_change(db, app, from_status=ApplicationStatus.UNDER_REVIEW, to_status=ApplicationStatus.SHORTLISTED, changed_by_user_id=actor_id)
                record_application_status_change(db, app, from_status=ApplicationStatus.SHORTLISTED, to_status=ApplicationStatus.INTERVIEWING, changed_by_user_id=actor_id)
                record_application_status_change(db, app, from_status=ApplicationStatus.INTERVIEWING, to_status=ApplicationStatus.OFFERED, changed_by_user_id=actor_id)
            elif target_status == ApplicationStatus.REJECTED:
                record_application_status_change(db, app, from_status=ApplicationStatus.NEW, to_status=ApplicationStatus.REJECTED, changed_by_user_id=actor_id)

            db.flush()

            # Run deterministic evaluation
            eval_service.evaluate_application(db, application_id=app.id, recruiter_id=job.recruiter_id)

            # Add sample recruiter note for shortlisted and offered candidates
            if target_status in (ApplicationStatus.SHORTLISTED, ApplicationStatus.OFFERED):
                note = RecruiterNote(
                    application_id=app.id,
                    recruiter_id=job.recruiter_id,
                    body=f"Candidate {cand.name} demonstrates excellent domain qualifications and strong match metrics. Moving forward.",
                )
                db.add(note)
                db.flush()

    db.commit()
    db.close()
    print("[+] CareerSync AI database seeded successfully with deterministic, multi-domain demonstration data!")


if __name__ == "__main__":
    seed_database()
