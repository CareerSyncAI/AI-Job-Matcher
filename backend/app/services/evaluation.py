import hashlib
import json
import logging
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy import inspect
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models.entities import (
    Application,
    CandidateProfile,
    EvaluatedSkill,
    EvaluationRun,
    EvidenceClaim,
    Job,
    MatchResult,
    RecruiterNote,
    Resume,
)
from app.models.enums import (
    ApplicationStatus,
    EvaluatedSkillStatus,
    EvaluationStatus,
    EvidenceConfidence,
    EvidenceKind,
)
from app.schemas.evaluations import (
    CandidateCardDTO,
    CandidateEvidenceItem,
    sanitize_character_offsets,
)
from app.services.scoring import (
    EvaluatedRequirement,
    Weights,
    calculate_weighted_score,
    education_satisfies,
)
from app.services.semantic_matcher import (
    AIServiceDiagnosticMatcher,
    BaseSemanticMatcher,
    SublinearTFCosineMatcher,
)
from app.services.taxonomy import taxonomy

logger = logging.getLogger(__name__)


def get_scoring_matcher_id(matcher_or_engine_or_name: Any) -> str:
    """
    Returns the stable identifier of the semantic matcher that actually produces ranking scores.
    For diagnostic matchers (e.g. AIServiceDiagnosticMatcher), returns the underlying fallback
    matcher that actually generates the score, since diagnostic embeddings do not influence ranking.
    """
    if matcher_or_engine_or_name is None:
        return "SublinearTFCosineMatcher"
    if isinstance(matcher_or_engine_or_name, str):
        if matcher_or_engine_or_name in ("AIServiceDiagnosticMatcher", "diagnostic", "embedding"):
            return "SublinearTFCosineMatcher"
        return matcher_or_engine_or_name
    if hasattr(matcher_or_engine_or_name, "scoring_matcher_id"):
        return matcher_or_engine_or_name.scoring_matcher_id
    if hasattr(matcher_or_engine_or_name, "semantic_matcher"):
        return get_scoring_matcher_id(matcher_or_engine_or_name.semantic_matcher)
    if hasattr(matcher_or_engine_or_name, "fallback_matcher"):
        return get_scoring_matcher_id(matcher_or_engine_or_name.fallback_matcher)
    return getattr(matcher_or_engine_or_name, "__class__", type(matcher_or_engine_or_name)).__name__


def extract_canonical_skill_from_claim_text(claim_text: str | None, candidate_skill_names: list[str]) -> str | None:
    """Extract exact canonical skill name from claim text without unsafe substring collisions."""
    if not claim_text or not candidate_skill_names:
        return None

    # 1. Exact canonical prefixes used by evaluation engine
    if claim_text.startswith("Directly matched skill from resume: "):
        candidate = claim_text[len("Directly matched skill from resume: "):].strip()
        for name in candidate_skill_names:
            if name.casefold() == candidate.casefold():
                return name

    if claim_text.startswith("Skill '") and "' declared in candidate profile credentials" in claim_text:
        try:
            candidate = claim_text.split("Skill '", 1)[1].split("'", 1)[0].strip()
            for name in candidate_skill_names:
                if name.casefold() == candidate.casefold():
                    return name
        except IndexError:
            pass

    if claim_text.startswith("Transferable skill recognized for ") and " via " in claim_text:
        try:
            candidate = claim_text.split("Transferable skill recognized for ", 1)[1].split(" via ", 1)[0].strip()
            for name in candidate_skill_names:
                if name.casefold() == candidate.casefold():
                    return name
        except IndexError:
            pass

    if claim_text.startswith("No direct or transferable evidence detected for '"):
        try:
            candidate = claim_text.split("No direct or transferable evidence detected for '", 1)[1].split("'", 1)[0].strip()
            for name in candidate_skill_names:
                if name.casefold() == candidate.casefold():
                    return name
        except IndexError:
            pass

    # 2. Strict whole-word token boundary matching (prevents Java vs JavaScript substring collisions)
    import re
    # Sort candidate names descending by length so longer names match first if both present
    sorted_names = sorted(candidate_skill_names, key=len, reverse=True)
    for name in sorted_names:
        pattern = rf"(?:\b|'){re.escape(name)}(?:\b|')"
        if re.search(pattern, claim_text, flags=re.IGNORECASE):
            return name

    return None


def compute_evaluation_fingerprint(
    *,
    job: Job,
    candidate: CandidateProfile,
    resume: Resume | None,
    weights: Weights,
    scoring_version: str = "deterministic-v2-taxonomy",
    semantic_matcher: BaseSemanticMatcher | str | None = None,
) -> str:
    """
    Computes a deterministic SHA-256 fingerprint representing every input that influences scoring:
    1. Scoring engine version, actual scoring semantic matcher type, and taxonomy version
    2. Scoring weights (skills, experience, education, semantic)
    3. Job requirements:
       - Sorted normalized skills with required & min_years
       - Minimum experience years
       - Education requirement
       - Normalized job title & description (influencing semantic corpus)
    4. Candidate scoring inputs:
       - Candidate name and headline (consumed by candidate semantic corpus)
       - SHA-256 hash of normalized extracted resume text (scoring input)
       - Total experience years
       - Education degree & explicit credentials (safe against None or malformed skills)
    Excludes non-scoring job metadata (e.g., location, department, status, work_arrangement).
    """
    weights.validate()

    actual_matcher_id = get_scoring_matcher_id(semantic_matcher)

    # 1. Normalized job skills
    normalized_job_skills: list[dict[str, Any]] = []
    for skill in sorted(
        job.skills or [],
        key=lambda s: (
            (taxonomy.normalize(s.name) or s.name).strip().casefold(),
            bool(getattr(s, "required", False)),
            float(getattr(s, "min_years", 0.0) or 0.0),
        ),
    ):
        skill_canon = taxonomy.normalize(skill.name) or skill.name
        normalized_job_skills.append({
            "name": skill_canon.strip().casefold(),
            "required": bool(skill.required),
            "min_years": float(skill.min_years) if skill.min_years is not None else None,
        })

    # 2. Normalized job corpus (influences semantic matcher)
    job_title_norm = (job.title or "").strip()
    job_desc_norm = (job.description or "").strip()
    job_text_payload = f"{job_title_norm}\n{job_desc_norm}"
    job_corpus_hash = hashlib.sha256(job_text_payload.encode("utf-8")).hexdigest()

    # 3. Normalized extracted resume text hash (actual scoring text input)
    extracted_text = (resume.extracted_text or "") if resume else ""
    # Normalize line endings and whitespace to prevent formatting-only drift
    normalized_extracted = "\n".join(line.rstrip() for line in extracted_text.splitlines() if line.strip())
    resume_text_hash = hashlib.sha256(normalized_extracted.encode("utf-8")).hexdigest()

    # 4. Candidate attributes consumed by evaluation
    candidate_declared_skills: list[str] = []
    candidate_degree: str | None = None
    if candidate.education and isinstance(candidate.education, dict):
        candidate_degree = candidate.education.get("degree")
        raw_skills = candidate.education.get("skills")
        if isinstance(raw_skills, (list, tuple, set)):
            for s in raw_skills:
                if isinstance(s, str):
                    canon = taxonomy.normalize(s) or s
                    candidate_declared_skills.append(canon.strip().casefold())
    candidate_declared_skills = sorted(set(candidate_declared_skills))

    payload = {
        "scoring_version": scoring_version,
        "semantic_matcher": actual_matcher_id,
        "taxonomy_version": "v1-canonical",
        "weights": {
            "skills": int(weights.skills),
            "experience": int(weights.experience),
            "education": int(weights.education),
            "semantic": int(weights.semantic),
        },
        "job_skills": normalized_job_skills,
        "experience_min_years": float(job.experience_min_years or 0.0),
        "education_required": (job.education_required or "Any").strip().casefold(),
        "job_corpus_hash": job_corpus_hash,
        "resume_text_hash": resume_text_hash,
        "candidate": {
            "name": (candidate.name or "").strip().casefold() or None,
            "headline": (candidate.headline or "").strip().casefold() or None,
            "total_experience_years": float(candidate.total_experience_years) if candidate.total_experience_years is not None else None,
            "degree": candidate_degree.strip().casefold() if candidate_degree else None,
            "declared_skills": candidate_declared_skills,
        },
    }

    serialized = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class BaseEvaluationEngine(ABC):
    """Abstract boundary separating deterministic evaluation from future AI-enhanced implementations."""

    @abstractmethod
    def evaluate(
        self,
        *,
        job: Job,
        candidate: CandidateProfile,
        resume: Resume | None,
        weights: Weights,
        precomputed_candidate_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Produce deterministic/explainable scoring factors and evidence items."""
        pass


class DeterministicEvaluationEngine(BaseEvaluationEngine):
    """
    Production-grade deterministic evaluation engine.
    Applies:
    1. Canonical taxonomy skill extraction & contextual disambiguation
    2. Strict transferable skill resolution (no unmapped inferences)
    3. Overlap-free experience tenure calculation
    4. Education degree hierarchy evaluation
    5. Explainable sublinear TF cosine semantic similarity with concept overlap
    6. Verbatim snippet evidence claims with confidence ratings
    """

    def __init__(self, semantic_matcher: BaseSemanticMatcher | None = None) -> None:
        self.semantic_matcher = semantic_matcher or SublinearTFCosineMatcher()

    def evaluate(
        self,
        *,
        job: Job,
        candidate: CandidateProfile,
        resume: Resume | None,
        weights: Weights,
        precomputed_candidate_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        weights.validate()

        resume_text = (resume.extracted_text or "") if resume else ""

        if precomputed_candidate_data is not None:
            detected_skills_map = precomputed_candidate_data["detected_skills_map"]
            unsupported_skills_map = precomputed_candidate_data["unsupported_skills_map"]
            all_candidate_skills = precomputed_candidate_data["all_candidate_skills"]
            candidate_years_raw = precomputed_candidate_data.get("candidate_years_raw", candidate.total_experience_years)
            candidate_degree = precomputed_candidate_data.get("candidate_degree")
            candidate_corpus = precomputed_candidate_data.get("candidate_corpus")
        else:
            # 1. Extract supported and unsupported skill mentions from resume text using full taxonomy
            skill_evidence = taxonomy.extract_skill_evidence_from_text(resume_text)
            extracted_from_resume = skill_evidence["supported"]
            detected_skills_map = {s["canonical_name"].casefold(): s for s in extracted_from_resume}
            unsupported_skills_map = {s["canonical_name"].casefold(): s for s in skill_evidence["unsupported"]}

            # Also pull explicit skills declared in candidate profile
            candidate_declared_skills: set[str] = set()
            if candidate.education and isinstance(candidate.education, dict):
                raw_skills = candidate.education.get("skills")
                if isinstance(raw_skills, (list, tuple, set)):
                    for s in raw_skills:
                        if isinstance(s, str):
                            canon = taxonomy.normalize(s) or s
                            candidate_declared_skills.add(canon.casefold())

            # Declared skills cannot override an explicit unsupported/negated mention in the resume
            valid_declared_skills: set[str] = set()
            for s in candidate_declared_skills:
                if s not in unsupported_skills_map:
                    valid_declared_skills.add(s)

            # Combine all candidate competencies (demonstrated supported skills + uncontradicted declared skills)
            all_candidate_skills = set(detected_skills_map.keys()).union(valid_declared_skills)
            candidate_years_raw = candidate.total_experience_years
            candidate_degree = None
            if candidate.education and isinstance(candidate.education, dict):
                candidate_degree = candidate.education.get("degree")
            candidate_corpus = None

        evaluated_requirements: list[EvaluatedRequirement] = []
        evaluated_skills_records: list[dict[str, Any]] = []
        evidence_claims_records: list[dict[str, Any]] = []

        matched_skills: list[str] = []
        transferable_skills: list[str] = []
        missing_skills: list[str] = []

        matched_required_count = 0

        # Evaluate each skill in the job requisition
        for job_skill in job.skills:
            skill_canon = taxonomy.normalize(job_skill.name) or job_skill.name
            skill_norm = skill_canon.casefold()

            if skill_norm in all_candidate_skills:
                # Direct match found
                matched_skills.append(job_skill.name)
                if job_skill.required:
                    matched_required_count += 1

                status_val = EvaluatedSkillStatus.MATCHED
                evaluated_requirements.append(
                    EvaluatedRequirement(required=job_skill.required, status=status_val)
                )
                claim_id = uuid4()
                evaluated_skills_records.append({
                    "name": job_skill.name,
                    "status": status_val,
                    "evidence_ref": str(claim_id),
                })

                snippet_info = detected_skills_map.get(skill_norm)
                if snippet_info:
                    snippet_text = snippet_info.get("snippet")
                    char_start = snippet_info.get("character_start")
                    char_end = snippet_info.get("character_end")
                    confidence = EvidenceConfidence.HIGH
                    evidence_kind = EvidenceKind.DIRECT
                    claim_text = f"Directly matched skill from resume: {job_skill.name}"
                    source_sec = "unknown"
                    claim_str = f"Documented proficiency in {job_skill.name}."
                else:
                    snippet_text = None
                    char_start = None
                    char_end = None
                    confidence = EvidenceConfidence.MEDIUM
                    evidence_kind = EvidenceKind.DIRECT
                    claim_text = f"Candidate declared {job_skill.name}"
                    source_sec = "candidate_profile"
                    claim_str = f"Candidate declared {job_skill.name}"

                evidence_claims_records.append({
                    "id": claim_id,
                    "claim_type": "skill_match",
                    "claim_text": claim_text,
                    "source_snippet": snippet_text,
                    "source_section": source_sec,
                    "character_start": char_start,
                    "character_end": char_end,
                    "confidence": confidence,
                    "evidence_kind": evidence_kind,
                    "type": "matched",
                    "requirement": job_skill.name,
                    "claim": claim_str,
                    "required": job_skill.required,
                    "details": snippet_text,
                })

            else:
                # Check for explicit transferable mapping
                transferable_match = None
                for c_skill in all_candidate_skills:
                    if taxonomy.is_transferable(c_skill, skill_canon):
                        transferable_match = c_skill
                        break

                if transferable_match:
                    transferable_skills.append(job_skill.name)
                    status_val = EvaluatedSkillStatus.TRANSFERABLE
                    evaluated_requirements.append(
                        EvaluatedRequirement(required=job_skill.required, status=status_val)
                    )
                    claim_id = uuid4()
                    evaluated_skills_records.append({
                        "name": job_skill.name,
                        "status": status_val,
                        "evidence_ref": str(claim_id),
                    })
                    snippet_info = detected_skills_map.get(transferable_match.casefold())
                    snippet_text = snippet_info.get("snippet") if snippet_info else None
                    char_start = snippet_info.get("character_start") if snippet_info else None
                    char_end = snippet_info.get("character_end") if snippet_info else None

                    evidence_claims_records.append({
                        "id": claim_id,
                        "claim_type": "transferable_skill",
                        "claim_text": f"Transferable skill recognized for {job_skill.name} via {transferable_match.title()}",
                        "source_snippet": snippet_text,
                        "source_section": "unknown",
                        "character_start": char_start,
                        "character_end": char_end,
                        "confidence": EvidenceConfidence.MEDIUM,
                        "evidence_kind": EvidenceKind.INFERRED,
                        "type": "transferable",
                        "requirement": job_skill.name,
                        "claim": f"Transferable adjacent competency detected ({transferable_match.title()}).",
                        "required": job_skill.required,
                        "details": snippet_text,
                    })
                else:
                    missing_skills.append(job_skill.name)
                    unsupported_info = unsupported_skills_map.get(skill_norm)
                    if unsupported_info and unsupported_info.get("unsupported_reason") == "negated":
                        status_val = EvaluatedSkillStatus.GAP
                        claim_type = "skill_gap"
                        claim_text = f"Candidate explicitly indicated no experience with '{job_skill.name}'"
                        claim_summary = f"Confirmed skill gap for {job_skill.name} based on resume statement."
                        evidence_type = "gap"
                        confidence = EvidenceConfidence.HIGH
                        snippet_text = unsupported_info.get("snippet")
                        char_start = unsupported_info.get("character_start")
                        char_end = unsupported_info.get("character_end")
                    elif unsupported_info:
                        status_val = EvaluatedSkillStatus.NOT_DETECTED
                        reason = unsupported_info.get("unsupported_reason", "unsupported")
                        claim_type = "not_detected"
                        claim_text = (
                            f"Unsupported mention ({reason.replace('_', ' ')}) for '{job_skill.name}'; "
                            "not credited as demonstrated proficiency"
                        )
                        claim_summary = f"Mention of '{job_skill.name}' did not demonstrate direct proficiency."
                        evidence_type = "not_detected"
                        confidence = EvidenceConfidence.LOW
                        snippet_text = unsupported_info.get("snippet")
                        char_start = unsupported_info.get("character_start")
                        char_end = unsupported_info.get("character_end")
                    else:
                        # Missing mention: status is NOT_DETECTED, not GAP (preserves Uncertainty First principle)
                        status_val = EvaluatedSkillStatus.NOT_DETECTED
                        claim_type = "not_detected"
                        claim_text = f"No direct or transferable evidence detected for '{job_skill.name}'"
                        claim_summary = f"No documented evidence of '{job_skill.name}' found in provided documents."
                        evidence_type = "not_detected"
                        confidence = EvidenceConfidence.LOW
                        snippet_text = None
                        char_start = None
                        char_end = None

                    evaluated_requirements.append(
                        EvaluatedRequirement(required=job_skill.required, status=status_val)
                    )
                    claim_id = uuid4()
                    evaluated_skills_records.append({
                        "name": job_skill.name,
                        "status": status_val,
                        "evidence_ref": str(claim_id),
                    })
                    evidence_claims_records.append({
                        "id": claim_id,
                        "claim_type": claim_type,
                        "claim_text": claim_text,
                        "source_snippet": snippet_text,
                        "source_section": "unknown",
                        "character_start": char_start,
                        "character_end": char_end,
                        "confidence": confidence,
                        "evidence_kind": EvidenceKind.DIRECT,
                        "type": evidence_type,
                        "requirement": job_skill.name,
                        "claim": claim_summary,
                        "required": job_skill.required,
                        "details": snippet_text,
                    })

        # Calculate skills score with both required and preferred skills contribution
        required_job_skills = [s for s in job.skills if s.required]
        preferred_job_skills = [s for s in job.skills if not s.required]

        if required_job_skills and preferred_job_skills:
            req_matched = matched_required_count + 0.5 * sum(1 for s in transferable_skills if any(js.name == s and js.required for js in job.skills))
            pref_matched = (len(matched_skills) - matched_required_count) + 0.5 * sum(1 for s in transferable_skills if any(js.name == s and not js.required for js in job.skills))
            req_ratio = req_matched / len(required_job_skills)
            pref_ratio = pref_matched / len(preferred_job_skills)
            skills_score = round(min(max((0.80 * req_ratio + 0.20 * pref_ratio) * 100, 0.0), 100.0), 1)
        elif required_job_skills:
            req_matched = matched_required_count + 0.5 * sum(1 for s in transferable_skills if any(js.name == s and js.required for js in job.skills))
            skills_score = round(min(max((req_matched / len(required_job_skills)) * 100, 0.0), 100.0), 1)
        elif preferred_job_skills:
            pref_matched = len(matched_skills) + 0.5 * len(transferable_skills)
            skills_score = round(min(max((pref_matched / len(preferred_job_skills)) * 100, 0.0), 100.0), 1)
        else:
            skills_score = 100.0

        # 2. Experience Score (truthful unknown handling)
        if candidate_years_raw is None:
            candidate_years_raw = candidate.total_experience_years
        required_years = float(job.experience_min_years or 0.0)

        if candidate_years_raw is None:
            candidate_years = None
            tenure_delta = None
            exp_status = "not_provided"
            experience_score = 50.0 if required_years > 0 else 100.0
            exp_claim = f"Total experience tenure was not provided or detected in candidate documents (Required: {required_years} yrs)."
            exp_details = "Experience duration could not be reliably calculated from document. Evaluated as insufficient evidence."
            exp_confidence = EvidenceConfidence.LOW
        else:
            candidate_years = float(candidate_years_raw)
            tenure_delta = round(candidate_years - required_years, 2)
            exp_confidence = EvidenceConfidence.HIGH
            if required_years <= 0:
                experience_score = 100.0
                exp_status = "matched"
            else:
                exp_ratio = candidate_years / required_years
                experience_score = round(min(max(exp_ratio * 100, 0.0), 100.0), 1)
                exp_status = "matched" if tenure_delta >= 0 else "gap"
            exp_claim = f"Candidate has {candidate_years} yrs of experience (Target: {required_years} yrs)."
            exp_details = (
                f"Tenure satisfies requirement ({candidate_years} yrs >= {required_years} yrs)."
                if tenure_delta >= 0
                else f"Deficit of {abs(tenure_delta)} yrs against target requirement."
            )

        evidence_claims_records.append({
            "claim_type": f"experience_{exp_status}",
            "claim_text": f"{candidate_years} years vs required {required_years} years" if candidate_years is not None else f"Experience not specified vs required {required_years} years",
            "source_snippet": None,
            "source_section": "experience",
            "confidence": exp_confidence,
            "evidence_kind": EvidenceKind.DIRECT,
            "type": exp_status,
            "requirement": "Minimum Experience Threshold",
            "claim": exp_claim,
            "details": exp_details,
        })

        # 3. Education Score (no invented "Bachelor" default)
        if candidate_degree is None and candidate.education and isinstance(candidate.education, dict):
            candidate_degree = candidate.education.get("degree")

        required_degree = job.education_required or "Any"

        if required_degree == "Any":
            education_score = 100.0
            edu_status = "matched"
            edu_details = "Job accepts any educational background."
        elif not candidate_degree or candidate_degree in ("Not Specified", "None", ""):
            education_score = 40.0
            edu_status = "not_provided"
            edu_details = f"Education credential not provided or detected; required: {required_degree}."
        elif education_satisfies(candidate_degree, required_degree):
            education_score = 100.0
            edu_status = "matched"
            edu_details = f"Degree level ({candidate_degree}) satisfies requirement ({required_degree})."
        else:
            education_score = 50.0
            edu_status = "gap"
            edu_details = f"Degree level ({candidate_degree}) does not satisfy required {required_degree}."

        evidence_claims_records.append({
            "claim_type": f"education_{edu_status}",
            "claim_text": f"Degree level: {candidate_degree or 'Not Specified'} vs required {required_degree}",
            "source_snippet": None,
            "source_section": "education",
            "confidence": EvidenceConfidence.HIGH if candidate_degree else EvidenceConfidence.LOW,
            "evidence_kind": EvidenceKind.DIRECT,
            "type": edu_status,
            "requirement": "Education Requirement",
            "claim": f"Candidate degree ({candidate_degree or 'Not Specified'}) evaluated against requirement ({required_degree}).",
            "details": edu_details,
        })

        # 4. Semantic Similarity Score (using Sublinear TF Cosine Matcher)
        if candidate_corpus is None:
            candidate_corpus = f"{candidate.name or ''} {candidate.headline or ''} {resume_text} {' '.join(all_candidate_skills)}"
        job_corpus = f"{job.title} {job.description} {' '.join(s.name for s in job.skills)}"

        semantic_result = self.semantic_matcher.match(
            candidate_text=candidate_corpus,
            job_text=job_corpus,
            candidate_skills=list(all_candidate_skills),
            job_skills=[s.name for s in job.skills],
        )
        semantic_score = semantic_result.similarity_score

        # Genuine token fuzzy overlap score using standard library difflib
        import difflib
        skill_cand_str = " ".join(sorted(all_candidate_skills))
        skill_job_str = " ".join(sorted(s.name.casefold() for s in job.skills))
        rapidfuzz_score = (
            round(difflib.SequenceMatcher(None, skill_cand_str, skill_job_str).ratio() * 100, 1)
            if skill_cand_str and skill_job_str
            else 0.0
        )

        # 5. Composite Weighted Overall Fit Score
        overall_score = calculate_weighted_score(
            weights,
            skills=skills_score,
            experience=experience_score,
            education=education_score,
            semantic=semantic_score,
        )

        # 6. Transparent Comparative Ranking Attributions
        why_ranked_here = [
            f"Matched {len(matched_skills)} core requirements: {', '.join(matched_skills[:4]) if matched_skills else 'None'}.",
        ]
        if candidate_years is not None:
            if tenure_delta is not None and tenure_delta >= 0:
                why_ranked_here.append(f"Experience level satisfies requirements ({candidate_years} yrs vs {required_years} yrs required).")
            elif candidate_years > 0:
                why_ranked_here.append(f"Holds relevant foundational experience ({candidate_years} yrs).")
        if transferable_skills:
            why_ranked_here.append(f"Transferable adjacent competencies recognized: {', '.join(transferable_skills)}.")
        if semantic_result.matched_concepts:
            why_ranked_here.append(f"Strong conceptual overlap with role requirements ({', '.join(semantic_result.matched_concepts[:3])}).")

        why_not_higher = []
        if missing_skills:
            why_not_higher.append(f"Not detected in documents: {', '.join(missing_skills[:4])}.")
        if candidate_years is None:
            why_not_higher.append("Experience tenure was not provided or could not be detected from resume.")
        elif tenure_delta is not None and tenure_delta < 0:
            why_not_higher.append(f"Experience deficit of {abs(tenure_delta)} years below target requirement.")
        if edu_status == "gap":
            why_not_higher.append(f"Degree level ({candidate_degree}) below target ({required_degree}).")
        elif edu_status == "not_provided":
            why_not_higher.append(f"Education credential not detected; required: {required_degree}.")
        if semantic_result.missing_concepts:
            why_not_higher.append(f"Limited contextual coverage on: {', '.join(semantic_result.missing_concepts[:2])}.")

        # Signal quality reflects truthfulness
        has_required_gap = (tenure_delta is not None and tenure_delta < 0) or edu_status == "gap"
        has_not_detected = len(missing_skills) > 0 or candidate_years is None or edu_status == "not_provided"
        if not has_required_gap and not has_not_detected:
            signal_quality = "clean_match"
        elif has_required_gap:
            signal_quality = "requirement_gap"
        elif has_not_detected:
            signal_quality = "conflicting_signal"
        else:
            signal_quality = "requirement_alert"

        return {
            "overall_score": overall_score,
            "skills_score": skills_score,
            "experience_score": experience_score,
            "education_score": education_score,
            "semantic_score": semantic_score,
            "rapidfuzz_score": rapidfuzz_score,
            "tenure_delta_years": tenure_delta,
            "signal_quality": signal_quality,
            "why_ranked_here": why_ranked_here,
            "why_not_higher": why_not_higher,
            "ranking_attribution": {
                "matched_skills": matched_skills,
                "transferable_skills": transferable_skills,
                "missing_skills": missing_skills,
                "semantic_diagnostics": semantic_result.diagnostics,
            },
            "evaluated_skills": evaluated_skills_records,
            "evidence_claims": evidence_claims_records,
            "matched_skills": matched_skills,
            "transferable_skills": transferable_skills,
            "missing_skills": missing_skills,
        }



def _sort_key_datetime(dt: datetime | None) -> float:
    if dt is None:
        return float("-inf")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.timestamp()


class EvaluationService:
    """Orchestrates evaluation runs and persistence of MatchResult and evidence claims."""

    def __init__(self, engine: BaseEvaluationEngine | None = None) -> None:
        if engine is not None:
            self.engine = engine
            return

        settings = get_settings()
        if settings.semantic_matcher.lower() == "embedding":
            matcher: BaseSemanticMatcher = AIServiceDiagnosticMatcher(
                base_url=settings.ai_service_url,
                api_key=settings.ai_service_api_key,
                timeout_seconds=settings.ai_semantic_timeout_seconds,
            )
        else:
            matcher = SublinearTFCosineMatcher()
        self.engine = DeterministicEvaluationEngine(semantic_matcher=matcher)

    def evaluate_application(
        self,
        db: Session,
        *,
        application_id: UUID,
        recruiter_id: UUID,
        commit: bool = True,
    ) -> EvaluationRun:
        application = (
            db.query(Application)
            .options(
                selectinload(Application.job).selectinload(Job.skills),
                selectinload(Application.candidate),
                selectinload(Application.resume),
            )
            .filter(Application.id == application_id)
            .one_or_none()
        )
        if not application:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Application not found.")

        job = application.job
        if job.recruiter_id != recruiter_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found.")

        weights = Weights(
            skills=float(job.skills_weight),
            experience=float(job.experience_weight),
            education=float(job.education_weight),
            semantic=float(job.semantic_weight),
        )

        candidate = application.candidate
        resume = application.resume

        eval_result = self.engine.evaluate(
            job=job,
            candidate=candidate,
            resume=resume,
            weights=weights,
        )

        config_hash = compute_evaluation_fingerprint(
            job=job,
            candidate=candidate,
            resume=resume,
            weights=weights,
            scoring_version="deterministic-v2-taxonomy",
            semantic_matcher=getattr(self.engine, "semantic_matcher", None),
        )

        now_dt = datetime.now(UTC)
        run = EvaluationRun(
            application_id=application.id,
            status=EvaluationStatus.COMPLETED,
            scoring_version="deterministic-v2-taxonomy",
            weights_used={
                "skills": job.skills_weight,
                "experience": job.experience_weight,
                "education": job.education_weight,
                "semantic": job.semantic_weight,
            },
            configuration_hash=config_hash,
            created_at=now_dt,
            completed_at=now_dt,
        )
        db.add(run)
        db.flush()

        # Create MatchResult
        match_result = MatchResult(
            evaluation_run_id=run.id,
            overall_score=eval_result["overall_score"],
            skills_score=eval_result["skills_score"],
            experience_score=eval_result["experience_score"],
            education_score=eval_result["education_score"],
            semantic_score=eval_result["semantic_score"],
            rapidfuzz_score=eval_result["rapidfuzz_score"],
            tenure_delta_years=eval_result["tenure_delta_years"],
            signal_quality=eval_result["signal_quality"],
            ranking_attribution=eval_result["ranking_attribution"],
            why_ranked_here=eval_result["why_ranked_here"],
            why_not_higher=eval_result["why_not_higher"],
        )
        db.add(match_result)
        db.flush()

        for es in eval_result["evaluated_skills"]:
            db.add(
                EvaluatedSkill(
                    match_result_id=match_result.id,
                    name=es["name"],
                    status=es["status"],
                    evidence_ref=es.get("evidence_ref"),
                )
            )

        for ec in eval_result["evidence_claims"]:
            db.add(
                EvidenceClaim(
                    id=ec.get("id") or uuid4(),
                    match_result_id=match_result.id,
                    claim_type=ec["claim_type"],
                    claim_text=ec["claim_text"],
                    source_snippet=ec["source_snippet"],
                    source_section=ec.get("source_section"),
                    character_start=ec.get("character_start"),
                    character_end=ec.get("character_end"),
                    confidence=ec.get("confidence"),
                    evidence_kind=ec.get("evidence_kind"),
                )
            )

        if commit:
            db.commit()
            db.refresh(run)
        else:
            db.flush()
            db.refresh(run)
        return run

    @staticmethod
    def get_candidate_card(
        db: Session,
        *,
        application: Application,
        recruiter_id: UUID,
        semantic_matcher: BaseSemanticMatcher | str | None = None,
    ) -> CandidateCardDTO:
        job = application.job
        candidate = application.candidate
        resume = application.resume

        # Check if evaluation_runs are already loaded to avoid N+1 queries in batch listings
        app_state = inspect(application)
        if "evaluation_runs" not in app_state.unloaded:
            sorted_runs = sorted(
                application.evaluation_runs,
                key=lambda r: (_sort_key_datetime(r.created_at), _sort_key_datetime(r.completed_at), str(r.id)),
                reverse=True,
            )
            latest_run = sorted_runs[0] if sorted_runs else None
        else:
            latest_run = (
                db.query(EvaluationRun)
                .options(
                    selectinload(EvaluationRun.match_result).selectinload(MatchResult.evaluated_skills),
                    selectinload(EvaluationRun.match_result).selectinload(MatchResult.evidence_claims),
                )
                .filter(EvaluationRun.application_id == application.id)
                .order_by(
                    EvaluationRun.created_at.desc(),
                    EvaluationRun.completed_at.desc(),
                    EvaluationRun.id.desc(),
                )
                .first()
            )

        # Compute current expected configuration fingerprint for job + candidate + resume
        current_config_hash: str | None = None
        fingerprint_calc_error = False
        if job and candidate:
            try:
                weights = Weights(
                    skills=float(job.skills_weight),
                    experience=float(job.experience_weight),
                    education=float(job.education_weight),
                    semantic=float(job.semantic_weight),
                )
                current_config_hash = compute_evaluation_fingerprint(
                    job=job,
                    candidate=candidate,
                    resume=resume,
                    weights=weights,
                    semantic_matcher=semantic_matcher,
                )
            except Exception as exc:
                logger.warning(
                    "Fingerprint calculation failed for application %s (job %s, candidate %s): %s",
                    application.id,
                    job.id,
                    candidate.id,
                    exc,
                )
                current_config_hash = None
                fingerprint_calc_error = True

        # Determine evaluation status and freshness explicitly
        eval_status = "not_evaluated"
        is_fresh = False
        display_run: EvaluationRun | None = None

        if latest_run is None:
            eval_status = "not_evaluated"
            is_fresh = False
            display_run = None
        elif latest_run.status in (EvaluationStatus.QUEUED, EvaluationStatus.RUNNING):
            eval_status = "pending"
            is_fresh = False
            display_run = None
        elif latest_run.status == EvaluationStatus.FAILED:
            eval_status = "failed"
            is_fresh = False
            display_run = None
        elif latest_run.status == EvaluationStatus.COMPLETED:
            display_run = latest_run
            # Current only when configuration_hash is verifiable and matches current config
            if (
                latest_run.configuration_hash is not None
                and current_config_hash is not None
                and latest_run.configuration_hash == current_config_hash
            ):
                eval_status = "current"
                is_fresh = True
            elif fingerprint_calc_error:
                eval_status = "unknown"
                is_fresh = False
            else:
                eval_status = "stale"
                is_fresh = False

        match_result = display_run.match_result if (display_run and display_run.match_result) else None

        # Fetch recruiter notes
        if "notes" not in app_state.unloaded:
            sorted_notes = sorted(
                application.notes,
                key=lambda n: (_sort_key_datetime(n.created_at), str(n.id)),
                reverse=True,
            )
            notes = sorted_notes[0] if sorted_notes else None
        else:
            notes = (
                db.query(RecruiterNote)
                .filter(RecruiterNote.application_id == application.id)
                .order_by(RecruiterNote.created_at.desc())
                .first()
            )

        evidence_items: list[CandidateEvidenceItem] = []
        if match_result:
            skills = match_result.evaluated_skills or []
            job_skill_names = [js.name for js in (job.skills or [])]
            resume_len = len(resume.extracted_text) if (resume and resume.extracted_text) else None
            for claim in match_result.evidence_claims:
                ctype = claim.claim_type.lower()
                if "gap" in ctype:
                    evidence_type = "gap"
                elif "transferable" in ctype:
                    evidence_type = "transferable"
                elif "not_detected" in ctype or "missing" in ctype:
                    evidence_type = "not_detected"
                elif "not_provided" in ctype:
                    evidence_type = "not_provided"
                else:
                    evidence_type = "matched"

                matched_skill_name = next(
                    (s.name for s in skills if s.evidence_ref and s.evidence_ref == str(claim.id)),
                    None,
                )
                if not matched_skill_name:
                    matched_skill_name = extract_canonical_skill_from_claim_text(claim.claim_text, job_skill_names)

                job_skill = next((js for js in (job.skills or []) if js.name.casefold() == (matched_skill_name or "").casefold()), None)

                req_name = job_skill.name if job_skill else (matched_skill_name or claim.claim_type.replace("_", " ").title())
                is_req = job_skill.required if job_skill else None

                c_start, c_end = sanitize_character_offsets(
                    claim.character_start,
                    claim.character_end,
                    text_length=resume_len,
                )

                evidence_items.append(
                    CandidateEvidenceItem(
                        requirement=req_name,
                        claim=claim.claim_text,
                        sourceText=claim.source_snippet,
                        type=evidence_type,
                        details=claim.source_snippet,
                        required=is_req,
                        source_section=claim.source_section or "unknown",
                        character_start=c_start,
                        character_end=c_end,
                    )
                )

        candidate_skills = []
        if candidate.education and isinstance(candidate.education, dict):
            raw_cand_skills = candidate.education.get("skills")
            if isinstance(raw_cand_skills, (list, tuple, set)):
                candidate_skills = [str(s) for s in raw_cand_skills if s is not None]

        status_map = {
            ApplicationStatus.NEW: "new",
            ApplicationStatus.UNDER_REVIEW: "under_review",
            ApplicationStatus.SHORTLISTED: "shortlisted",
            ApplicationStatus.INTERVIEWING: "interviewing",
            ApplicationStatus.OFFERED: "offered",
            ApplicationStatus.HIRED: "hired",
            ApplicationStatus.REJECTED: "rejected",
        }
        ui_status = status_map.get(application.status, ApplicationStatus.NEW.value)

        return CandidateCardDTO(
            id=candidate.id,
            application_id=application.id,
            jobId=job.id,
            name=candidate.name or candidate.email or "Applicant",
            currentRole=candidate.headline or "Candidate",
            location=candidate.location,
            experienceYears=candidate.total_experience_years or 0.0,
            education=candidate.education.get("degree") if isinstance(candidate.education, dict) else "Degree",
            skills=candidate_skills,
            certifications=[],
            matchScore=match_result.overall_score if match_result else 0.0,
            skillScore=match_result.skills_score if match_result else 0.0,
            experienceScore=match_result.experience_score if match_result else 0.0,
            educationScore=match_result.education_score if match_result else 0.0,
            semanticScore=match_result.semantic_score if match_result else 0.0,
            matchedSkills=((match_result.ranking_attribution.get("matched_skills") or []) if match_result and isinstance(match_result.ranking_attribution, dict) else []),
            transferableSkills=((match_result.ranking_attribution.get("transferable_skills") or []) if match_result and isinstance(match_result.ranking_attribution, dict) else []),
            missingSkills=((match_result.ranking_attribution.get("missing_skills") or []) if match_result and isinstance(match_result.ranking_attribution, dict) else []),
            status=ui_status,
            evidence=evidence_items,
            recruiterNotes=notes.body if notes else None,
            evaluation_status=eval_status,
            is_fresh=is_fresh,
            evaluated_at=display_run.completed_at if display_run else None,
        )
