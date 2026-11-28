# Recommendations API Contract (Frontend Handoff)

## Endpoint Overview

`GET /api/v1/jobs/recommendations`

Calculates and returns ranked open jobs matching the authenticated candidate's demonstrated and declared competencies.

---

## Authentication & Authorization
- **Role Requirement**: `CANDIDATE` (HTTP 403 Forbidden for non-candidates).
- **Headers**:
  ```http
  Authorization: Bearer <candidate_jwt_token>
  ```

---

## Query Parameters

| Parameter | Type | Required | Default | Bounds | Description |
|---|---|---|---|---|---|
| `limit` | `integer` | No | `10` | `1 <= limit <= 50` | Maximum number of recommended jobs to return. |
| `resume_id` | `UUID` | No | `null` | Valid UUIDv4 | Specific completed resume ID to base matching on. |

### Resume Selection Rules
1. **Explicit Selection (`?resume_id=<uuid>`)**:
   - The supplied resume must exist and belong to the authenticated candidate. If not, returns **HTTP 404 Not Found**.
   - The selected resume must have `processing_status == "completed"`. If still processing or failed, returns **HTTP 400 Bad Request**.
2. **Implicit Default (No `resume_id` supplied)**:
   - Evaluates against the candidate's latest completed resume (`created_at.desc(), id.desc()`).
   - If the candidate has no completed resumes, returns unranked latest open jobs (fallback).

---

## Response Schema

**HTTP 200 OK**
Returns `list[JobResponse]` sorted by:
1. `overall_score` (descending)
2. `created_at` (descending)
3. `id` (ascending tie-breaker)

Each job in the list conforms to `JobResponse`:
```json
[
  {
    "id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "title": "Senior Python Backend Engineer",
    "description": "Architect scalable APIs with FastAPI and PostgreSQL.",
    "company_name": "Tech Corp",
    "location": "Remote",
    "job_type": "full_time",
    "workplace_type": "remote",
    "experience_min_years": 3,
    "experience_max_years": 6,
    "education_required": "Bachelor's",
    "status": "open",
    "skills": [
      {
        "id": "1fa85f64-5717-4562-b3fc-2c963f66afa1",
        "name": "Python",
        "category": "Backend Engineering",
        "required": true
      },
      {
        "id": "1fa85f64-5717-4562-b3fc-2c963f66afa2",
        "name": "FastAPI",
        "category": "Backend Engineering",
        "required": true
      }
    ],
    "created_at": "2026-11-20T10:00:00Z"
  }
]
```

*Note: Internal scoring weights are stripped (`hide_internal_weights=True`) for candidate safety.*

---

## Error Codes

- `400 Bad Request`: `{"detail": "Selected resume analysis is not completed yet."}`
- `401 Unauthorized`: Missing or invalid Bearer token.
- `403 Forbidden`: Authenticated user is not a candidate.
- `404 Not Found`: `{"detail": "Resume not found or does not belong to candidate."}`
