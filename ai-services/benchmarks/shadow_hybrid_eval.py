"""Isolated shadow-evaluation comparison for Workstream G.

Compares raw relevance signals and two variants with the same mandatory-evidence gate:
1. Existing deterministic baseline (BaselineSemanticMatcher)
2. Section-aware lexical baseline (sublinear TF cosine over all sections)
3. MiniLM semantic relevance (SentenceEmbeddingMatcher raw cosine)
4. Evidence-gated lexical relevance
5. Evidence-gated hybrid relevance (mandatory-evidence tier + 0.5*lexical + 0.5*MiniLM)

Includes an independent 8-case hard evaluation set (transferable skills, terminology
variations, relevant experience, alternative descriptions, and negated mandatory skills).
"""
from __future__ import annotations

import json
import math
import re
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

from benchmarks.run_challenge import load_groups  # noqa: E402
from src.similarity.baseline_matcher import BaselineSemanticMatcher  # noqa: E402
from src.similarity.embedding_matcher import SentenceEmbeddingMatcher  # noqa: E402
from src.similarity.evidence import evaluate_skill_evidence  # noqa: E402

TOKEN_RE = re.compile(r"[A-Za-z0-9.+#/-]{2,}")


def _profile_full_text(profile: dict[str, Any]) -> str:
    parts = [
        profile.get("headline") or "",
        profile.get("experience_summary") or "",
        *(profile.get("skills") or []),
    ]
    sections = profile.get("sections") or {}
    if isinstance(sections, dict):
        parts.extend(str(v) for v in sections.values() if v)
    return " ".join(parts)


def _job_full_text(job: dict[str, Any]) -> str:
    parts = [
        job.get("title") or "",
        job.get("description") or "",
        *(job.get("required_skills") or []),
        *(job.get("preferred_skills") or []),
    ]
    return " ".join(parts)


def section_aware_lexical_cosine(profile: dict[str, Any], job: dict[str, Any]) -> float:
    cand_tokens = Counter(t.casefold() for t in TOKEN_RE.findall(_profile_full_text(profile)))
    job_tokens = Counter(t.casefold() for t in TOKEN_RE.findall(_job_full_text(job)))
    if not cand_tokens or not job_tokens:
        return 0.0
    cand_vec = {k: 1.0 + math.log(v) for k, v in cand_tokens.items()}
    job_vec = {k: 1.0 + math.log(v) for k, v in job_tokens.items()}
    dot = sum(cand_vec[k] * job_vec[k] for k in cand_vec.keys() & job_vec.keys())
    norm_c = math.sqrt(sum(v * v for v in cand_vec.values()))
    norm_j = math.sqrt(sum(v * v for v in job_vec.values()))
    return round(dot / (norm_c * norm_j), 4) if norm_c and norm_j else 0.0


def mandatory_support_ratio(profile: dict[str, Any], job: dict[str, Any]) -> float:
    req = job.get("required_skills") or []
    if not req:
        return 1.0
    ev = evaluate_skill_evidence(profile, job)
    supported_req = sum(
        1 for row in ev["evidence_breakdown"]
        if row["category"] == "required" and row["status"] == "supported"
    )
    return supported_req / len(req)


INDEPENDENT_HARD_PAIRS = [
    {
        "id": "hard-transfer-k8s-ecs",
        "job": {
            "title": "Platform Engineer",
            "description": "Manage container orchestration, CI/CD pipelines, and cloud infrastructure.",
            "required_skills": ["Docker", "Kubernetes"],
            "preferred_skills": ["Terraform"],
        },
        "higher": {
            "id": "transfer-orch",
            "profile": {
                "headline": "Cloud Infrastructure Engineer",
                "sections": {"experience": "Built Docker images and operated AWS ECS container orchestration clusters with Terraform."},
            },
        },
        "lower": {
            "id": "unrelated-qa",
            "profile": {
                "headline": "Manual QA Tester",
                "sections": {"experience": "Executed manual regression checklists for desktop accounting software."},
            },
        },
    },
    {
        "id": "hard-terminology-variation",
        "job": {
            "title": "Security Operations Analyst",
            "description": "Monitor alerts, incident response, and endpoint data protection.",
            "required_skills": ["SIEM", "Data Loss Prevention"],
            "preferred_skills": ["Python"],
        },
        "higher": {
            "id": "term-expanded",
            "profile": {
                "headline": "SOC Analyst",
                "sections": {"experience": "Investigated alerts using a security information and event management tool and configured DLP policies."},
            },
        },
        "lower": {
            "id": "term-negated",
            "profile": {
                "headline": "SOC Analyst",
                "sections": {"experience": "No experience with SIEM or Data Loss Prevention; assisted with password resets."},
            },
        },
    },
    {
        "id": "hard-relevant-vs-seniority-mismatch",
        "job": {
            "title": "Staff Distributed Systems Engineer",
            "description": "Architect high-throughput event streaming and fault-tolerant microservices.",
            "required_skills": ["Python", "Kafka"],
            "preferred_skills": ["PostgreSQL"],
        },
        "higher": {
            "id": "staff-arch",
            "profile": {
                "headline": "Principal Backend Architect",
                "sections": {"experience": "Architected high-throughput Python and Kafka event streaming pipelines and PostgreSQL clusters."},
            },
        },
        "lower": {
            "id": "intern-course",
            "profile": {
                "headline": "CS Student",
                "sections": {"experience": "Completed a 2-week internship; learning Python and reading about Kafka."},
            },
        },
    },
    {
        "id": "hard-alt-description-observability",
        "job": {
            "title": "Site Reliability Engineer",
            "description": "Maintain service reliability, distributed tracing, and automated alerting.",
            "required_skills": ["Kubernetes", "Prometheus"],
            "preferred_skills": ["Go"],
        },
        "higher": {
            "id": "alt-desc-sre",
            "profile": {
                "headline": "Reliability Engineer",
                "sections": {"experience": "Operated Kubernetes workloads, built Prometheus metrics dashboards, and wrote Golang exporters."},
            },
        },
        "lower": {
            "id": "alt-desc-neg",
            "profile": {
                "headline": "Frontend Developer",
                "sections": {"experience": "Built React UI forms. No experience with Kubernetes or Prometheus; designed a go-live checklist."},
            },
        },
    },
]


def main() -> None:
    baseline = BaselineSemanticMatcher()
    embedding = SentenceEmbeddingMatcher(fallback_enabled=False)

    groups = load_groups()
    challenge_results: dict[str, dict[str, int]] = {
        "baseline_raw": {"correct": 0, "ties": 0, "reversed": 0},
        "section_lexical": {"correct": 0, "ties": 0, "reversed": 0},
        "minilm_raw": {"correct": 0, "ties": 0, "reversed": 0},
        "evidence_gated_lexical": {"correct": 0, "ties": 0, "reversed": 0},
        "evidence_gated_hybrid": {"correct": 0, "ties": 0, "reversed": 0},
    }

    t0 = time.perf_counter()
    for group in groups:
        job = group["job_requisition"]
        scores: dict[str, dict[str, tuple[float, ...]]] = {}
        for case in group["cases"]:
            prof = case["candidate_profile"]
            b_out = baseline.match(prof, job)
            e_out = embedding.match(prof, job)
            lex = section_aware_lexical_cosine(prof, job)
            mand = mandatory_support_ratio(prof, job)
            b_raw = b_out.raw_similarity
            e_raw = float(e_out.diagnostics["unclamped_raw_cosine"])
            hybrid = 0.5 * lex + 0.5 * e_raw
            scores[case["id"]] = {
                "baseline_raw": (b_raw,),
                "section_lexical": (lex,),
                "minilm_raw": (e_raw,),
                "evidence_gated_lexical": (mand, lex),
                "evidence_gated_hybrid": (mand, hybrid),
            }
        for higher, lower, _ in group["qualification_order"]:
            for key in challenge_results:
                hi, lo = scores[higher][key], scores[lower][key]
                if hi > lo:
                    challenge_results[key]["correct"] += 1
                elif hi == lo:
                    challenge_results[key]["ties"] += 1
                else:
                    challenge_results[key]["reversed"] += 1

    hard_results = {k: {"correct": 0, "ties": 0, "reversed": 0} for k in challenge_results}
    for pair in INDEPENDENT_HARD_PAIRS:
        job = pair["job"]
        pair_scores = {}
        for side in ("higher", "lower"):
            prof = pair[side]["profile"]
            b_out = baseline.match(prof, job)
            e_out = embedding.match(prof, job)
            lex = section_aware_lexical_cosine(prof, job)
            mand = mandatory_support_ratio(prof, job)
            b_raw = b_out.raw_similarity
            e_raw = float(e_out.diagnostics["unclamped_raw_cosine"])
            pair_scores[side] = {
                "baseline_raw": (b_raw,),
                "section_lexical": (lex,),
                "minilm_raw": (e_raw,),
                "evidence_gated_lexical": (mand, lex),
                "evidence_gated_hybrid": (mand, 0.5 * lex + 0.5 * e_raw),
            }
        for key in hard_results:
            hi, lo = pair_scores["higher"][key], pair_scores["lower"][key]
            if hi > lo:
                hard_results[key]["correct"] += 1
            elif hi == lo:
                hard_results[key]["ties"] += 1
            else:
                hard_results[key]["reversed"] += 1

    print(
        json.dumps(
            {
                "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1),
                "challenge_qualification_order_10_pairs": challenge_results,
                "independent_hard_pairs_4_pairs": hard_results,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
