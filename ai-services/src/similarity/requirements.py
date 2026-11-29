"""Evaluate explicit requirements that need more than a skill mention."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from src.extractors.education_extractor import (
    EducationExtractor,
    certification_key,
    degree_requirement,
    is_known_certification,
)
from src.extractors.experience_extractor import DATE_RANGE_PATTERN, merged_months, parse_date_range
from src.normalizers.taxonomy import ALIAS_LOOKUP, REQUIREMENT_TOOL_ALIASES

_DURATION_PREFIX = re.compile(r"(?:at least\s+)?([1-9]\d?)\+?\s+years?\s+(?:of\s+)?(?:experience (?:with|in)\s+)?(.+)", re.I)
_DURATION_SUFFIX = re.compile(r"(.+?)\s*\((?:at least\s+)?([1-9]\d?)\+?\s+years?\)", re.I)
_QUANTIFIED = re.compile(r"\b\d+(?:\.\d+)?\+?\s*(?:years?|months?)\b", re.I)
_DATED_USE = re.compile(r"^(?:i\s+)?(?:used|worked with|operated|maintained|configured)\s+(.{1,100}?)\s+from\s+", re.I)
_CONNECTOR = re.compile(r"\s+(and|or)\s+", re.I)
_ALTERNATIVE_WORDING = re.compile(r"\b(?:and/or|or equivalent|equivalent experience)\b", re.I)
_KNOWN_SKILLS = ALIAS_LOOKUP.keys() | REQUIREMENT_TOOL_ALIASES.keys()


def requirement_skill_key(label: str) -> str:
    normalized = " ".join(label.casefold().split())
    if aliases := REQUIREMENT_TOOL_ALIASES.get(normalized):
        return aliases[0].casefold()
    return ALIAS_LOOKUP.get(normalized, (normalized,))[0].casefold()


@dataclass
class QualificationEvidence:
    status: str
    quote: str | None
    kind: str
    note: str
    details: dict[str, Any] = field(default_factory=dict)


class RequirementEvaluator:
    """Use only the resume sections relevant to qualification-specific evidence."""

    def __init__(
        self, sections: dict[str, str], classify: Callable[[str, str | None], tuple[str, str | None, str, str]],
        *, has_resume_text: bool,
    ) -> None:
        self.sections = sections
        self.classify = classify
        self.has_resume_text = has_resume_text
        self.education = EducationExtractor()
        self.as_of = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    def evaluate(self, label: str) -> QualificationEvidence:
        if label.casefold() in _KNOWN_SKILLS:
            return self._atomic(label)
        if _ALTERNATIVE_WORDING.search(label):
            return self._ambiguous()
        if degree_requirement(label) or certification_key(label):
            # Well-formed standalone credentials take precedence over words inside a specialization.
            if " or " not in label.casefold() and (
                not _CONNECTOR.search(label) or not self._all_atoms(_CONNECTOR.split(label)[::2])
            ):
                return self._atomic(label)
        parts = _CONNECTOR.split(label)
        if len(parts) > 1 and self._all_atoms(parts[::2]):
            operators = {part.casefold() for part in parts[1::2]}
            if len(operators) == 1:
                return self._compound(parts[::2], operators.pop())
            return self._ambiguous()
        if " or " in label.casefold() or re.search(r"\sAND\s", label):
            return self._ambiguous()
        if _QUANTIFIED.search(label) and not self._duration(label):
            return QualificationEvidence(
                "insufficient_information", None, "ambiguous_requirement",
                "Clarify the required duration and which skill or role it applies to.",
            )
        return self._atomic(label)

    @staticmethod
    def _duration(label: str) -> tuple[str, int] | None:
        if match := _DURATION_PREFIX.fullmatch(label):
            atom, years = match[2].strip(), int(match[1])
        elif match := _DURATION_SUFFIX.fullmatch(label):
            atom, years = match[1].strip(), int(match[2])
        else:
            return None
        return (atom, years * 12) if atom.casefold() in _KNOWN_SKILLS else None

    def _all_atoms(self, labels: list[str]) -> bool:
        return all(
            label.casefold() in _KNOWN_SKILLS
            or self._duration(label) or degree_requirement(label) or self._certification_spec(label)[0]
            for label in labels
        )

    @staticmethod
    def _ambiguous() -> QualificationEvidence:
        return QualificationEvidence(
            "insufficient_information", None, "ambiguous_requirement",
            "Clarify the accepted alternatives and any conditions in this requirement.",
        )

    @staticmethod
    def _certification_spec(label: str) -> tuple[str | None, bool]:
        cert_label = re.sub(r"^(?:active|current|valid)\s+", "", label, flags=re.IGNORECASE)
        return certification_key(cert_label), cert_label != label

    def _atomic(self, label: str) -> QualificationEvidence:
        if label.casefold() not in _KNOWN_SKILLS:
            if duration := self._duration(label):
                return self._dated_skill(*duration)
            if degree := degree_requirement(label):
                return self._degree(*degree)
            key, active_required = self._certification_spec(label)
            if key:
                return self._certification(key, active_required=active_required)
        status, quote, kind, note = self.classify(label, None)
        if kind == "unmentioned" and not self.has_resume_text:
            return QualificationEvidence(
                "insufficient_information", None, "insufficient_material",
                "The supplied resume text is too sparse to assess this requirement.",
            )
        return QualificationEvidence(status, quote, kind, note)

    def _compound(self, labels: list[str], operator: str) -> QualificationEvidence:
        evidence = [self._atomic(label) for label in labels]
        statuses = {row.status for row in evidence}
        if operator == "or":
            status = "supported" if "supported" in statuses else (
                "insufficient_information" if "insufficient_information" in statuses else "not_detected"
            )
        else:
            status = "not_detected" if "not_detected" in statuses else (
                "insufficient_information" if "insufficient_information" in statuses else "supported"
            )
        selected = next((row.quote for row in evidence if row.status == status and row.quote), None)
        components = [
            {"requirement": label, "status": row.status, "verification_type": row.kind,
             "evidence_quote": row.quote, "note": row.note, **row.details}
            for label, row in zip(labels, evidence, strict=True)
        ]
        if status == "supported":
            note = "At least one accepted alternative has evidence." if operator == "or" else "Each jointly required component has evidence."
        else:
            unresolved = ", ".join(label for label, row in zip(labels, evidence, strict=True) if row.status != "supported")
            note = f"Review the evidence for {unresolved}."
        return QualificationEvidence(status, selected, f"compound_{operator}", note, {"components": components})

    def _dated_skill(self, skill: str, minimum: int) -> QualificationEvidence:
        status, quote, kind, _ = self.classify(skill, None)
        details: dict[str, Any] = {"minimum_months": minimum}
        if kind == "explicit_negation" or kind.startswith("conflicting"):
            return QualificationEvidence(status, quote, kind, "The resume contains a denial or conflicting statements about this skill.", details)
        target = requirement_skill_key(skill)
        intervals = []
        sources = []
        for line in (self.sections.get("experience") or "").splitlines():
            text = line.strip().lstrip("-•* ").rstrip(".")
            use = _DATED_USE.match(text)
            if not use or requirement_skill_key(use[1]) != target:
                continue
            if use[1].casefold() == "lambda":
                # Bare Lambda can denote a language feature. The dated-use form
                # must spell out the provider when the requirement is AWS Lambda.
                continue
            dates = DATE_RANGE_PATTERN.fullmatch(text, use.end())
            bounds = parse_date_range(dates, self.as_of) if dates else None
            if bounds and bounds[0] <= bounds[1] and self.classify(skill, text)[2] == "demonstrated_context":
                intervals.append(bounds[:2])
                sources.append(line.strip())
        months = merged_months(intervals)
        if not sources:
            return QualificationEvidence(
                "insufficient_information", quote, "skill_duration_unverified",
                f"Confirm time using {skill}. General employment dates, undated mentions and self-reported year totals do not establish this minimum.",
                details,
            )
        details.update({"documented_months": months, "supporting_quotes": list(dict.fromkeys(sources))})
        return QualificationEvidence(
            "supported" if months >= minimum else "insufficient_information",
            sources[0], "dated_skill_use" if months >= minimum else "skill_duration_unverified",
            f"Dated {skill} use covers {months} months against the {minimum}-month minimum.",
            details,
        )

    def _degree(self, level: str, field_name: str | None) -> QualificationEvidence:
        rows = self.education.degrees(self.sections.get("education", ""))
        matches = [row for row in rows if row["degree_level"] == level and (
            field_name is None or (row["field_of_study"] or "").casefold() == field_name.casefold()
        )]
        if match := next((row for row in matches if row["status"] == "reported"), None):
            return QualificationEvidence(
                "supported", match["source_text"], "reported_degree",
                "The education section lists a matching degree. The award is self-reported.",
            )
        quote = matches[0]["source_text"] if matches else None
        return QualificationEvidence(
            "insufficient_information", quote, "degree_unverified",
            "Confirm completion, level and any required specialization." if not quote else
            "The matching degree is listed as pending or incomplete. Confirm whether it was awarded.",
        )

    def _certification(self, key: str, *, active_required: bool) -> QualificationEvidence:
        rows = self.education.certifications(self.sections.get("certifications", ""))
        matches = [row for row in rows if row["key"] == key]
        accepted = {"current"} if active_required else {"reported", "current"}
        if not is_known_certification(key):
            quote = matches[0]["source_text"] if matches else None
            return QualificationEvidence(
                "insufficient_information", quote, "certification_unverified",
                "Confirm the credential name, issuer and equivalence to the requirement.",
            )
        if match := next((row for row in matches if row["status"] in accepted), None):
            return QualificationEvidence(
                "supported", match["source_text"], "reported_certification",
                "A matching credential is reported. Confirm issuer and validity if required.",
                {"issuer": match["issuer"], "credential_status": match["status"]},
            )
        match = matches[0] if matches else None
        details = {"credential_status": match["status"], "issuer": match["issuer"]} if match else {}
        note = {
            "expired": "The matching credential is listed as expired. Confirm renewal or a replacement credential.",
            "in_progress": "The matching credential is listed as pending. Confirm that it was issued.",
        }.get(details.get("credential_status"), "Confirm the matching credential and its validity with the issuer.")
        return QualificationEvidence(
            "insufficient_information", match["source_text"] if match else None, "certification_unverified", note, details,
        )
