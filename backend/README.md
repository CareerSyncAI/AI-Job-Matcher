# CareerSync AI backend

The FastAPI backend owns authentication and role checks, recruiter jobs, candidate applications and withdrawal, private resume storage, ATS analysis runs, and deterministic evaluation snapshots. PostgreSQL stores domain records and status history.

Candidates can withdraw an eligible application they own via `POST /api/v1/applications/{application_id}/withdraw`. Withdrawal records a terminal `withdrawn` status, a history entry and an audit event.

Follow the [repository setup](../README.md#local-setup) for the virtual environment, `.env`, PostgreSQL and pgvector, Alembic, and startup. Settings load `backend/.env` from the backend working directory. The tracked [environment example](.env.example) includes the disposable SQLite option. Use PostgreSQL for the submission workflow and its migration chain.

The backend uses deterministic taxonomy and evidence extraction plus weighted skills, experience, education and sublinear TF-cosine scores. Recruiter ordering considers required-skill coverage. Its optional AI diagnostic adapter uses `POST /api/v1/ai/semantic-match` and the shared `X-AI-Service-Key` header. The backend retains deterministic ranking scores when the diagnostic service is unavailable.

- [Runtime architecture](../docs/ARCHITECTURE.md)
- [API reference](../docs/API.md) and [candidate match-results contract](docs/candidate-match-results-api.md)
- [Manual checklist and safe demo initialization](../README.md#submission-demo-and-manual-smoke-checklist)
