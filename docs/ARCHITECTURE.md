# CareerSync AI — System Architecture & Topology

**Status:** Authoritative Architectural Baseline  
**Target Milestone:** 5th Semester System Development Project (SGP)  

---

## 1. System Runtime Shape

```text
Next.js 16 (Port 3000) ──HTTP REST──► FastAPI Backend (Port 8000) ──SQLAlchemy 2.0──► PostgreSQL 16
(App Router, React 19)                ├── Security & Ownership Authority              ├── Relational schema
                                       ├── Deterministic Recruiter Ranking             └── pgvector (extension installed by migrations)
                                       └── Diagnostic Adapter ──────────────────────► AI Microservice (Port 8001)
                                            (CAREERSYNC_SEMANTIC_MATCHER)              ├── Contract v1.1.0 Standard
                                                                                       ├── PDF / DOCX Document Parsers
                                                                                       └── all-MiniLM-L6-v2 (CPU Diagnostic)
```

### Architectural Principles:
1. **Monolith as Security & Domain Authority:** The FastAPI backend (`backend/app`) is the sole arbiter of identity, role permissions, tenant isolation, and candidate ranking. Frontend routes and middleware are presentation layers, never authorization boundaries.
2. **Deterministic Recruiter Ranking Invariant:** Candidate ranking is driven 100% deterministically by `DeterministicEvaluationEngine` (`backend/app/services/evaluation.py`) using `CoverageTier` ordering and `SublinearTFCosineMatcher` ($1 + \ln(\text{tf})$).
3. **Diagnostic Neural Matcher Separation:** Dense neural embeddings (`sentence-transformers/all-MiniLM-L6-v2`) in `ai-services` serve strictly as an exploratory diagnostic signal under Contract v1.1.0. They do **not** dictate or override candidate ranking in production.
4. **Architectural Decision Record (ADR):** For the mathematical, distributional, and storage justification of this separation, see:
   - **[`docs/decisions/ADR-001-embedding-and-ranking-architecture.md`](decisions/ADR-001-embedding-and-ranking-architecture.md)**

---

## 2. Domain Data Flow

```text
Job Requisition ──► Requirements & Weights ──► Candidate Profile ──► Resume Document
                                                                           │
                                                                   Upload Validation
                                                                (10MB, PDF/DOCX, SHA-256)
                                                                           ▼
Application (Bridge) ──► EvaluationRun (Fingerprinted) ──► Immutable MatchResult (Snapshot)
                                                                ├── Required-skill coverage tier
                                                                ├── Weighted Fit Score (0-100)
                                                                ├── Verbatim Evidence Claims (Offsets)
                                                                └── Audit Event Logged
```

### Resume analysis and matching

1. A candidate uploads a PDF or DOCX to private storage, selects the active resume and starts an analysis run. The backend reuses extracted text when available or extracts the document text, runs the deterministic ATS analyzer, and stores a result or failure status. The UI polls the analysis run and displays its result for the selected resume.
2. Candidate job recommendations use the active resume. A submitted application links a candidate, job and resume. The backend evaluates skill evidence, tenure, education and lexical relevance and stores a point-in-time match snapshot. Recruiter ordering uses required-skill coverage and deterministic scoring. The candidate view exposes the candidate's own application and evidence.
3. The optional AI-service adapter uses cached CPU MiniLM for diagnostic similarity. The AI service falls back to deterministic TF-cosine if dense inference is unavailable and fallback is enabled. AI31 qualification notes and component evidence are available in the AI-service response. The backend adapter retains score diagnostics and uses its deterministic evaluator for application ranking. The pgvector table is reserved for future use. Image-only PDFs require a text layer or external OCR.

### Key domain rules
- **`Application` as First-Class Bridge:** Connects a candidate to a job. Recruiter uploads create application records under the job tenant without mutating the candidate's personal profile.
- **Candidate withdrawal** — An eligible application moves to terminal `withdrawn`, with the transition recorded in application history and the audit log. The candidate can inspect it under **Archived**.
- **`MatchResult` Immutability:** Match results are point-in-time immutable records. Changing job weights, updating a candidate profile, or triggering a batch re-evaluation produces a new `EvaluationRun`; historical evaluations are never overwritten in place.
- **Evidence grounding** — Text-backed claims retain source excerpts and offsets where available. Missing mentions, transferable evidence and uncertain qualifications require separate interpretation.

---

## 3. Security, Privacy & Invariant Boundaries

1. **Role-Based Tenant Isolation:**
   - Recruiters can only access candidates, applications, resumes, and evaluation notes associated with jobs they own.
   - Candidates can only inspect their own applications and profile resumes. Internal recruiter scoring weights are redacted (returned as 0).
2. **Document Ingestion Security:**
   - Streamed uploads are capped at 10 MB.
   - Content types are checked against magic bytes (`%PDF-`, `PK\x03\x04`).
   - PDF page limits (maximum 15 pages) and DOCX archive safety (decompression ceiling 30MB, entry count <= 500, ratio <= 50:1) prevent parser denial-of-service.
   - File storage keys are random UUIDs; direct filesystem paths are never stored in the database.
3. **Data Privacy & Local Inference:**
   - Zero candidate data or resume texts are transmitted to external third-party proprietary APIs (OpenAI, Gemini, Anthropic).
   - Candidate email addresses are masked (`j***e@domain.com`) in server logs.
   - AI microservice endpoints mandate `X-AI-Service-Key` header authentication.
