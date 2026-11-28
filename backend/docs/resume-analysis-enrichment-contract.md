# Resume Studio AI Enrichment Contract (Additive Proposal)

**Status:** Implementation-ready additive contract (non-breaking; deterministic ATS analysis remains authoritative and mandatory).
**Target Consumer:** Antigravity App (Resume Studio) via `GET /api/v1/resumes/{resume_id}/analysis` and `GET /api/v1/resumes/{resume_id}/analysis/{run_id}`.

---

## 1. Design Principles

1. **Deterministic ATS remains primary**: `ATSAnalysisSchema` (`overall_ats_score`, `grade`, `section_score`, `contact_score`, `impact_score`, `formatting_score`, `skills_score`, `issues`, `strengths`) is always produced by `ATSAnalyzer` even if `ai-services` is offline, disabled, or times out.
2. **Optional, additive `ai_enrichment` field**: Added as `ai_enrichment: ResumeAIEnrichmentSchema | null = None` inside `ATSAnalysisSchema` (or alongside `result` on `ResumeAnalysisStatusResponse`). Existing consumers that ignore unknown fields are unaffected.
3. **Standalone quality != job suitability**: No job-specific match scores, ranking tiers, or job-requisition gaps are computed here.
4. **No raw resume text in logs**: Diagnostic logs record only `resume_id`, `run_id`, `enrichment_status`, and latency.

---

## 2. Additive JSON Schema (`ai_enrichment`)

```json
{
  "ai_enrichment": {
    "status": "completed | fallback | skipped",
    "model_version": "ai-services-v1",
    "latency_ms": 18.4,
    "fallback_reason": null,
    "experience_findings": [
      {
        "title": "Senior Backend Engineer",
        "organization": "Acme Corp",
        "duration_months": 36,
        "is_current": true,
        "highlights": ["Built Python and FastAPI microservices"]
      }
    ],
    "education_findings": [
      {
        "degree": "B.S. Computer Science",
        "institution": "State University",
        "graduation_year": 2020
      }
    ],
    "skill_evidence": {
      "demonstrated": [
        {
          "canonical_name": "Python",
          "category": "Programming Languages",
          "snippet": "Built Python and FastAPI microservices",
          "confidence": "high"
        }
      ],
      "declared_only": [
        {
          "canonical_name": "Redis",
          "category": "Databases & Storage",
          "snippet": "Skills: Python, FastAPI, Redis",
          "confidence": "medium"
        }
      ],
      "unsupported_or_uncertain": [
        {
          "canonical_name": "Kubernetes",
          "reason": "learning_intent",
          "snippet": "Currently learning Kubernetes",
          "note": "Learning intent does not establish current proficiency."
        }
      ]
    },
    "recommendations": [
      {
        "category": "skills",
        "priority": "medium",
        "message": "Move demonstrated skills (Python, FastAPI) into bulleted impact statements with measurable outcomes.",
        "evidence_snippet": "Built Python and FastAPI microservices"
      }
    ]
  }
}
```

---

## 3. AI-Services Mapping & Error Semantics

| Enrichment Output | Existing AI-Services Capability | Fallback When Unavailable |
|---|---|---|
| `experience_findings` | `POST /api/v1/ai/extract-entities` (`ExperienceExtractor`) | `[]` |
| `education_findings` | `POST /api/v1/ai/parse-resume` (`sections.education`) | `[]` |
| `skill_evidence` | `POST /api/v1/ai/extract-entities` + backend `taxonomy.extract_skill_evidence_from_text` polarity filter | Backend `taxonomy.extract_skill_evidence_from_text` alone |

- **Timeout / Error Semantics**: Enrichment calls use a strict `3.0s` HTTP timeout. Any connection error, timeout, or `5xx` from `ai-services` sets `ai_enrichment.status = "fallback"` with a sanitized `fallback_reason` (`"ai_service_unavailable"` or `"ai_service_timeout"`) and **never** fails the `ResumeAnalysisRun`.
- **Measured Latency Budget**: Existing `ai-services` `/extract-entities` + `/parse-resume` are deterministic/CPU-light (<25 ms warm on typical 1-2 page resumes); no MiniLM inference is required for standalone Resume Studio enrichment.
