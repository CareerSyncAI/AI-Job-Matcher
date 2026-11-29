# CareerSync AI

CareerSync AI is a fifth-semester System Development Project (SGP) for Computer Engineering at CHARUSAT. It helps candidates understand their resumes and track applications, and helps recruiters manage requisitions and review evidence for job requirements.

| Candidate workspace | Recruiter workspace |
| --- | --- |
| Upload, switch and manage resumes in AI Resume Studio. Review ATS findings and personalized job recommendations. Apply, track progress, inspect match results and withdraw eligible applications. | Draft, publish and manage job requisitions. Set required and preferred skills, review ranked applicant evidence and update the application pipeline. |

## Architecture

The Next.js 16 and React 19 frontend uses TypeScript and Tailwind CSS. It calls a Python 3.11 FastAPI backend on port 8000. The backend owns authentication, role and resource authorization, resume storage, and deterministic evaluation. SQLAlchemy and Alembic manage PostgreSQL 16. A separate FastAPI AI service on port 8001 provides PDF/DOCX parsing, entity extraction and a CPU similarity diagnostic. Redis and Celery are optional for worker-backed processing.

Resume Studio starts a backend analysis run for the selected resume. The backend extracts text, computes heuristic ATS findings and stores the result for the UI to retrieve. Job matching evaluates required and preferred skills, experience, education and lexical similarity. Recruiter ordering uses deterministic required-skill coverage and weighted scoring. MiniLM provides a separate similarity diagnostic for human review. [System and data flow](docs/ARCHITECTURE.md)

## Integration verification

The verified integration commit is `56f2ed613c2721833262fe25b661ba64f313d2f8`. It includes AI31 at `454c1284fe8495efd441d3bfa1d3f8612ecfbeac`. All six jobs passed in GitHub Actions workflow **CI**, run **46253685590**. The run checked out PR #13's generated merge commit `14137497c736fd59b4d19135dfe26a9ba4ce3652`.

The successful jobs were Backend Tests on Ubuntu and Windows, AI Services Tests, Frontend Build & Type Check, PostgreSQL + pgvector Integration & Migrations, and Data Ingestion Tests. The main-branch release awaits explicit approval. [GitHub Actions run](https://github.com/CareerSyncAI/AI-Job-Matcher/actions/runs/46253685590)

## Local setup

Use Python 3.11, Node.js 20.9+ with npm, and Docker with the Compose plugin. Run the following steps from the repository root, using a separate terminal for each service.

### 1. PostgreSQL and migrations

```sh
docker compose up -d postgres
docker compose ps postgres
```

Wait for PostgreSQL to report healthy. Compose uses the PostgreSQL 16 image with pgvector. Use the disposable local database configured in `docker-compose.yml`, or supply a dedicated PostgreSQL 16 database with pgvector installed. The first migration enables the `vector` extension. On a managed database, arrange extension creation with the database administrator if the migration role lacks permission. [Database reference](docs/DATABASE.md)

### 2. Backend

```sh
cd backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

On Windows PowerShell use `.\.venv\Scripts\Activate.ps1` and `Copy-Item .env.example .env` in place of `source` and `cp`. Edit `backend/.env` before migrating.

| Setting | Local demo value or purpose |
| --- | --- |
| `CAREERSYNC_ENVIRONMENT` | `development` |
| `CAREERSYNC_DATABASE_URL` | Replace the example SQLite URL with `postgresql+psycopg://<db-user>:<db-password>@localhost:5432/<db-name>`. Substitute the values from the local Compose configuration or your disposable database. |
| `CAREERSYNC_JWT_SECRET` | Generate a private random value of at least 32 characters. Use `python -c "import secrets; print(secrets.token_urlsafe(48))"` locally. |
| `CAREERSYNC_AI_SERVICE_URL` and `CAREERSYNC_AI_SERVICE_API_KEY` | Use `http://localhost:8001` and a private local key shared with the AI service. |
| `CAREERSYNC_CORS_ORIGINS` | Include the exact frontend origin. The example includes `http://localhost:3000` and `http://127.0.0.1:3000`. |
| `CAREERSYNC_UPLOAD_DIRECTORY` | Use a writable directory for demo uploads. Relative paths resolve from `backend/`. |
| `CAREERSYNC_SECURE_COOKIES`, `CAREERSYNC_ENABLE_WORKER` and `CAREERSYNC_AUTO_SEED_DEMO_DATA` | Use `false` for local HTTP, default processing, and explicit demo setup. Redis is optional for this walkthrough. |

Keep `.env` and generated values local. For the PostgreSQL submission demo, use the configured database for both migration and runtime.

```sh
python -m alembic upgrade head
python -m alembic current
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The expected migration head is `0007_add_withdrawn_status`.

### 3. AI service

```sh
cd ai-services
python -m venv .venv
source .venv/bin/activate
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt
export AI_SERVICE_API_KEY='<same private local key as the backend>'
python -m uvicorn src.api.app:app --host 127.0.0.1 --port 8001
```

In PowerShell use `.\.venv\Scripts\Activate.ps1` and `$env:AI_SERVICE_API_KEY = '<same private local key as the backend>'`. The default `baseline` matcher works without model files. Dense diagnostics require a locally cached pinned MiniLM revision and fall back to lexical scoring if initialization or inference fails with fallback enabled. [AI service and optional model setup](ai-services/README.md)

### 4. Frontend

```sh
cd frontend
npm ci
npm run dev
```

Open [CareerSync AI](http://localhost:3000). The frontend defaults to `http://localhost:8000/api/v1`. For a different API address, set `NEXT_PUBLIC_API_URL` in `frontend/.env.local` and keep the frontend origin in the backend CORS list. Use one hostname consistently for the browser and web API for local authentication cookies. Verify the backend at [Swagger](http://localhost:8000/docs) and the AI service at [health](http://localhost:8001/health). AI-service health alone does not establish model readiness.

## Live smoke-test evidence

The integration smoke report covers `56f2ed6` in an isolated Windows development environment with synthetic data. The backend used a disposable SQLite database with `CAREERSYNC_ENABLE_WORKER=false`. The hosted PostgreSQL + pgvector job separately verified the PostgreSQL migration lifecycle.

| Method | Observed result |
| --- | --- |
| Authenticated API workflows | Both services answered health checks. Role violations returned 403. Recruiter job creation and required/preferred flags, synthetic PDF upload and analysis, ATS results, active resume switching and deletion, job discovery and recommendations, and candidate application creation passed. |
| Authenticated application status workflows | Withdrawal returned 200 and status `withdrawn`. Recruiter progression of the withdrawn application returned 409. A separate active application progressed through review, shortlist and interviewing, with the transitions in its history. |
| Headless Chrome via Playwright | Navigation covered Home, Login, Job Matches, My Applications and Resume Studio with zero reported page crashes or unhandled console runtime errors. |

The authenticated API checks covered the workflows above. Headless navigation covered page loading. The smoke report confirms application creation and linkage. The checklist below also covers interactive match-results inspection and the remaining manual UI assertions.

## Submission demo and manual smoke checklist

Start with an empty disposable local database and register separate candidate and recruiter accounts using private test credentials. Prepare two distinct synthetic PDFs or DOCX files with searchable text and no personal data. For optional prepopulated jobs and applicants, run `python seed.py` from the backend virtual environment after migrations and only against the disposable database. The script writes predictable demo users using a shared password, so keep auto-seeding off and the environment local. Seeded applicant rows contain synthetic text and are unsuitable for file upload/download checks.

Run both journeys in separate browser profiles and record pass or fail per item. Use two open jobs so one application can remain available for recruiter progression after the other is withdrawn.

- [ ] **Authentication and roles** — Sign in as each user. Verify role-specific navigation, inaccessible routes for the other role, and logout. Check that a recruiter cannot manage another recruiter's job or applications.
- [ ] **Recruiter job management** — Open **Job Requisitions**. Create and edit a draft, add at least one required skill and one preferred skill, and publish it. Verify the draft was private and the published job appears in the candidate's **Job Matches** directory. Keep a second open job for withdrawal. Close a demo job after the remaining checks.
- [ ] **Candidate upload and analysis** — Open **AI Resume Studio**. Upload a searchable synthetic PDF or DOCX and select **Start AI Analysis**. Verify the run reaches a terminal state and successful results show ATS findings and extracted skills from the uploaded document.
- [ ] **Resume switching and deletion** — Upload a second distinct document and switch the active resume in the archive. Check the selected analysis and application resume. Delete the unlinked document and confirm the archive and active selection remain usable. After submitting an application, verify deletion of its linked resume is blocked.
- [ ] **ATS results and recommendations** — Inspect the ATS section findings and recommendations against the selected resume. Open **Job Matches** and check recommendations after analysis. An empty or unavailable state should explain the missing prerequisite or lack of suitable jobs.
- [ ] **Candidate application and withdrawal** — Apply to both open jobs using an eligible resume. Verify both records in **My Applications**. Choose **Withdraw** and confirm on one active application. Refresh the **Archived** view and verify the **Withdrawn** status and history.
- [ ] **Match results and skill presentation** — Open **View Match Results** for the retained application when evaluation is available. Check the score, evidence and its freshness. Required and preferred labels should agree with the requisition. Missing preferred skills should not reduce displayed required coverage, and transferable or unverified evidence needs a distinct explanation. Candidate views should omit recruiter-only notes and weights.
- [ ] **Recruiter applicant progression** — Open **Applicant Pipeline** for the retained job. Move the application from Applied to Reviewed (under review) and then Shortlisted. Verify each recorded transition in the candidate's history and check that the withdrawn application remains terminal.

## Evaluation evidence and limitations

The recorded AI25 development slice used 15 synthetic resumes across five requisitions. Focal skill extraction and exact evidence classification each improved from **12/15 to 15/15**. On that slice, lexical and MiniLM ordered **5/10 and 6/10** topical pairs. Both scored **5/5** after applying the same mandatory-evidence gate. The inputs are small synthetic regression examples with no independent hiring outcomes. The results describe the AI service and do not establish real-applicant accuracy, ranking quality or hosted CI status. [AI25 results and method](ai-services/benchmarks/ai21-ai25-checkpoint.md)

- Image-only PDFs require a searchable text layer or external OCR. Layout and extraction quality vary with document structure.
- ATS scores are heuristic. Match scores are compatibility indices. Missing mentions, ambiguous qualifications, and unverified claims need human review.
- PostgreSQL migrations create a pgvector table for future use. The current ranking path uses lexical similarity.

The checklist is for operators repeating the demo. The observed smoke coverage is recorded above. [Documentation index](docs/README.md) · [Academic decks](docs/presentations/)
