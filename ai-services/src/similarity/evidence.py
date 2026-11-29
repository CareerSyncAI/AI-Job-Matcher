"""Conservative, schema-compatible evidence classification for skill mentions."""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from typing import Any, TypedDict

from src.normalizers.acronym_context import AMBIGUOUS_CONTEXT, skill_in_context
from src.normalizers.taxonomy import ALIAS_LOOKUP, CANONICAL_SKILLS, REQUIREMENT_TOOL_ALIASES
from src.similarity.requirements import RequirementEvaluator, requirement_skill_key

_NEGATION = re.compile(
    r"\b(?:no|not|never|without|lack(?:s|ed|ing)?)\b.{0,48}\b(?:experience|proficiency|expertise|use|uses|using|used|worked|knowledge|familiar)\b"
    r"|\b(?:do not|don't|did not|didn't)\b.{0,48}\b(?:experience|proficiency|expertise|use|using|knowledge)\b"
    r"|\b(?:not|never)\s+(?:proficient|experienced|familiar)\s+(?:with|in)\b",
    re.IGNORECASE,
)
_LEARNING = re.compile(
    r"\b(?:learning|studying|exploring|planning to learn|want to learn|beginner in)\b",
    re.IGNORECASE,
)
_DEMONSTRATION = re.compile(
    r"\b(?:built|developed|implemented|use|uses|used|using|created|maintained|deployed|designed|managed|"
    r"spearheaded|led|architected|engineered|operated|configured|build|deploy|implement|configure|operate|maintain|proficient|experienced|"
    r"expertise|years? of experience|worked with)\b",
    re.IGNORECASE,
)
_PROSPECTIVE = re.compile(
    r"\b(?:would|could|will|(?:plan(?:s|ned)?|intend(?:s|ed)?|propos(?:e[sd]?|ing))\s+to)\s+"
    r"(?:use|build|develop|implement|deploy|operate|configure|maintain|manage|work\s+with)\b",
    re.IGNORECASE,
)
_HISTORICAL_NEGATION = re.compile(
    r"\b(?:previously|formerly|at the time|before(?:\s+then)?|used to|earlier|in the past)\b",
    re.IGNORECASE,
)
_LATER_POSITIVE = re.compile(
    r"\b(?:later|since then|afterward|subsequently|now|currently|since \d{4})\b",
    re.IGNORECASE,
)
_OTHER_PARTICIPANT = (
    r"(?:(?:my|our|the|an?|another|external|third[- ]party)\s+"
    r"(?:external\s+)?(?:vendors?|suppliers?|contractors?|partners?|clients?|(?:[\w-]+\s+)?teams?|"
    r"employers?|companies|company|managers?|colleagues?|consultants?|agency|firm)"
    r"|(?:engineers?|developers?|staff|team)\s+(?:at|from)\s+"
    r"(?:another|an?|the|external|third[- ]party)\s+(?:vendors?|company|organization|agency|partners?|clients?|firm))\b"
)
_OTHER_SUBJECT = re.compile(rf"^(?:{_OTHER_PARTICIPANT}|they\b|he\b|she\b)", re.IGNORECASE)
_OTHER_AGENT = re.compile(rf"\bby\s+{_OTHER_PARTICIPANT}", re.IGNORECASE)
_OTHER_WORK = re.compile(
    rf"^(?:i\s+)?(?:observed|shadowed|watched|reviewed|assisted|supported|helped|"
    rf"collaborated\s+with|partnered\s+with|worked\s+with)\s+{_OTHER_PARTICIPANT}",
    re.IGNORECASE,
)
_OWN_USE = re.compile(
    r"\b(?:i|we|personally)\s+(?:used|built|deployed|operated|configured|implemented|maintained)\b"
    r"|\bto\s+(?:build|deploy|operate|configure|implement|maintain)\b",
    re.IGNORECASE,
)
_LIST_SEPARATOR = re.compile(r"[,;|•]")
_CLAUSE_CONNECTOR = re.compile(r"(?<=\s)(but|however|although|yet|whereas|while|and)(?=\s)", re.IGNORECASE)
_SENTENCE_BOUNDARY = re.compile(r"(?<=[.!?])\s+|[\n;]+")


def unique_skill_items(values: Iterable[str] | None) -> list[str]:
    """Remove case-insensitive duplicate skill labels without altering order."""
    result: list[str] = []
    seen: set[str] = set()
    for value in values or ():
        if not isinstance(value, str):
            continue
        item = value.strip()
        if item and item.casefold() not in seen:
            seen.add(item.casefold())
            result.append(item)
    return result


def unique_candidate_skills(values: Iterable[str] | None) -> list[str]:
    """Deduplicate declared aliases while preserving the first label."""
    labels = {}
    for item in unique_skill_items(values):
        labels.setdefault(skill_key(item), item)
    return list(labels.values())


def skill_key(label: str) -> str:
    normalized = " ".join(label.casefold().split())
    entry = ALIAS_LOOKUP.get(normalized)
    return entry[0].casefold() if entry else normalized


def distinct_text_lines(
    text: str, skills: set[str], seen: set[str], *, label_key: Callable[[str], str] = skill_key
) -> list[str]:
    """Keep prose intact while dropping exact copies of structured skill lists."""
    retained = []
    for line in text.splitlines():
        line = line.strip()
        key = " ".join(line.casefold().split())
        if not key or key in seen:
            continue
        items = {
            label_key(item) for part in _LIST_SEPARATOR.split(line)
            if (item := part.strip(" \t-*•"))
        } if skills else set()
        if not items or not items <= skills:
            seen.add(key)
            retained.append(line)
    return retained


def unique_profile_lines(
    candidate_profile: dict[str, Any], skills: Iterable[str] = (), *,
    label_key: Callable[[str], str] = skill_key,
) -> list[str]:
    """Collect verbatim profile lines once across headline, summary and sections."""
    sections = candidate_profile.get("sections")
    fields = [candidate_profile.get("headline"), candidate_profile.get("experience_summary")]
    if isinstance(sections, dict):
        fields.extend(sections.values())

    labels = {label_key(skill) for skill in skills}
    lines: list[str] = []
    seen: set[str] = set()
    for field in fields:
        if not isinstance(field, str):
            continue
        lines.extend(distinct_text_lines(field, labels, seen, label_key=label_key))
    return lines


class SkillEvidenceOutput(TypedDict):
    matched_key_concepts: list[str]
    missing_or_gap_concepts: list[str]
    evidence_status: dict[str, list[str]]
    evidence_breakdown: list[dict[str, Any]]


def evaluate_skill_evidence(
    candidate_profile: dict[str, Any], job_requisition: dict[str, Any]
) -> SkillEvidenceOutput:
    """Evaluate original profile text independently of semantic scoring or chunking."""
    skills = unique_skill_items(candidate_profile.get("skills"))
    # Keep claims in independent fields from becoming one classifier sentence.
    source_text = "\n".join(unique_profile_lines(candidate_profile, skills, label_key=requirement_skill_key))
    sentences = _SENTENCE_BOUNDARY.split(source_text)
    has_substantive_text = len(" ".join(source_text.split())) >= 20
    sections = candidate_profile.get("sections")
    evaluator = RequirementEvaluator(
        sections if isinstance(sections, dict) else {},
        lambda skill, source: _classify_skill_evidence(
            skill, skills if source is None else [], sentences if source is None else [source]
        ),
        has_resume_text=has_substantive_text,
    )
    evidence_status: dict[str, list[str]] = {
        "supported": [], "not_detected": [], "insufficient_information": [],
    }
    breakdown: list[dict[str, Any]] = []
    missing: list[str] = []
    seen: set[str] = set()
    for category in ("required", "preferred"):
        for skill in unique_skill_items(job_requisition.get(f"{category}_skills")):
            key = requirement_skill_key(skill)
            if key in seen:
                continue
            seen.add(key)
            row = evaluator.evaluate(skill)
            evidence_status[row.status].append(skill)
            if row.status != "supported":
                missing.append(skill)
            breakdown.append({
                "requirement": skill,
                "category": category,
                "status": row.status,
                "evidence_quote": row.quote,
                "verification_type": row.kind,
                "is_confirmed_gap": False,
                "note": row.note,
                **row.details,
            })

    return {
        "matched_key_concepts": evidence_status["supported"][:8],
        "missing_or_gap_concepts": missing[:5],
        "evidence_status": evidence_status,
        "evidence_breakdown": breakdown,
    }


def _requirement_pattern(skill: str) -> re.Pattern[str]:
    if skill.casefold() == ".net":
        # ASP.NET includes the .NET platform name; retain the leading dot in the match.
        return re.compile(r"(?<![A-Za-z0-9_-])(?:ASP)?(\.NET)(?![A-Za-z-])", re.IGNORECASE)
    return re.compile(rf"(?<![A-Za-z0-9_-])({re.escape(skill)})(?![A-Za-z-])", re.IGNORECASE)


def _search_terms_for_requirement(skill: str) -> list[str]:
    """Expand a skill requirement to its canonical name and taxonomy aliases (longest first)."""
    if specific := REQUIREMENT_TOOL_ALIASES.get(skill.casefold()):
        return sorted(specific, key=len, reverse=True)
    terms: list[str] = [skill]
    entry = ALIAS_LOOKUP.get(skill.casefold())
    if entry:
        canon, _ = entry
        terms.append(canon)
        terms.extend(CANONICAL_SKILLS.get(canon, ("", []))[1])
    deduped = unique_skill_items(terms)
    return sorted(deduped, key=lambda t: (-len(t), t.casefold()))


def _quote_encloses_mention(sentence: str, start: int, end: int) -> bool:
    pairs = {'"': '"', "'": "'", "“": "”", "‘": "’"}
    for opening, closing in pairs.items():
        left = sentence.rfind(opening, 0, start)
        right = sentence.find(closing, end)
        if left >= 0 and right >= end:
            return True
    return False


def _clauses(sentence: str, protected_connectors: set[int]) -> list[tuple[str, str]]:
    """Split contrast clauses and `and` clauses with independent action verbs."""
    pieces: list[tuple[int, int, str]] = []
    start = 0
    connector = ""
    for match in _CLAUSE_CONNECTOR.finditer(sentence):
        if match.start() not in protected_connectors:
            pieces.append((start, match.start(), connector))
            connector = match.group().casefold()
            start = match.end()
    pieces.append((start, len(sentence), connector))
    clauses: list[tuple[str, str]] = []
    prior_clause = ""
    prior_start = 0
    for start, end, connector in pieces:
        piece = sentence[start:end].strip()
        clause = piece
        if not clause:
            continue
        if connector == "and" and prior_clause:
            prior_has_action = bool(_NEGATION.search(prior_clause) or _LEARNING.search(prior_clause) or _DEMONSTRATION.search(prior_clause))
            clause_has_action = bool(_NEGATION.search(clause) or _LEARNING.search(clause) or _DEMONSTRATION.search(clause))
            if prior_has_action and not clause_has_action:
                clause = sentence[prior_start:end].strip()
        clauses.append((clause, connector))
        prior_clause = piece
        prior_start = start
    return clauses


def classify_skill_evidence(
    requirement: str, declared_skills: Iterable[str] | None, source_text: str | None
) -> tuple[str, str | None, str, str]:
    """Classify exact skill mentions, retaining uncertainty for conflicting claims."""
    skill = requirement.strip() if isinstance(requirement, str) else ""
    text = source_text if isinstance(source_text, str) else ""
    return _classify_skill_evidence(skill, unique_skill_items(declared_skills), _SENTENCE_BOUNDARY.split(text))


def _classify_skill_evidence(
    skill: str, declared_items: list[str], sentences: list[str]
) -> tuple[str, str | None, str, str]:
    if not skill:
        return "insufficient_information", None, "no_requirement_text", "Requirement is empty."

    search_terms = _search_terms_for_requirement(skill)
    patterns = [(term, _requirement_pattern(term)) for term in search_terms]
    declared = next(
        (item for item in declared_items if any(pat.fullmatch(item) for _, pat in patterns)),
        None,
    )
    compound_patterns = [pattern for term, pattern in patterns if _CLAUSE_CONNECTOR.search(term)]
    mentions: list[dict[str, str]] = []
    for sentence in sentences:
        # A connector inside a recognized skill name belongs to the mention.
        # Preserve that name while keeping surrounding clauses independent.
        protected_connectors = {
            connector.start()
            for pattern in compound_patterns
            for mention in pattern.finditer(sentence)
            for connector in _CLAUSE_CONNECTOR.finditer(sentence, mention.start(), mention.end())
        }
        external_subject = False
        for clause, connector in _clauses(sentence, protected_connectors):
            actor_clause = clause.lstrip(" \t-*•")
            external_subject = bool(_OTHER_SUBJECT.match(actor_clause)) or (
                external_subject and connector == "and" and bool(_DEMONSTRATION.match(actor_clause))
            )
            external_work = _OTHER_WORK.match(actor_clause)
            seen_spans: set[tuple[int, int]] = set()
            for term, pattern in patterns:
                alias = term.casefold()
                for match in pattern.finditer(clause):
                    if alias == "lambda" and not re.search(r"\b(?:aws|amazon|serverless)\b", clause, re.I):
                        continue
                    if alias in AMBIGUOUS_CONTEXT and not skill_in_context(alias, clause, match.end()):
                        continue
                    span = (match.start(), match.end())
                    if any(s <= span[0] and span[1] <= e for s, e in seen_spans):
                        continue
                    seen_spans.add(span)
                    quote_start = max(0, match.start() - 80, match.end() - 200) if match.end() > 200 else 0
                    quote = clause[quote_start:quote_start + 200]
                    context = clause[max(0, match.start() - 80):match.start()] + " " + clause[match.end():match.end() + 80]
                    negative = _NEGATION.search(context)
                    learning = _LEARNING.search(context)
                    prospective = _PROSPECTIVE.search(context)
                    demonstration = _DEMONSTRATION.search(context)
                    actor_is_third_party = external_subject or bool(_OTHER_AGENT.search(clause[match.end():match.end() + 80]))
                    actor_offset = len(clause) - len(actor_clause)
                    if external_work and not _OWN_USE.search(actor_clause, external_work.end(), match.start() - actor_offset):
                        actor_is_third_party = True
                    if _quote_encloses_mention(clause, match.start(), match.end()):
                        status, evidence_type = "insufficient_information", "quoted_mention"
                    elif actor_is_third_party:
                        status, evidence_type = "insufficient_information", "third_party_experience"
                    elif negative:
                        status, evidence_type = "not_detected", "explicit_negation"
                    elif learning:
                        status, evidence_type = "insufficient_information", "learning_intent"
                    elif prospective:
                        status, evidence_type = "insufficient_information", "prospective_use"
                    elif demonstration:
                        status, evidence_type = "supported", "demonstrated_context"
                    else:
                        status, evidence_type = "insufficient_information", "unqualified_mention"
                    mentions.append({
                        "status": status,
                        "type": evidence_type,
                        "quote": quote,
                        "clause": clause,
                        "connector": connector,
                    })

    supported = [item for item in mentions if item["status"] == "supported"]
    negated = [item for item in mentions if item["type"] == "explicit_negation"]
    if supported and negated:
        historical_denial = any(_HISTORICAL_NEGATION.search(item["clause"]) for item in negated)
        later_demonstration = any(_LATER_POSITIVE.search(item["clause"]) for item in supported)
        if historical_denial and later_demonstration:
            item = next(item for item in supported if _LATER_POSITIVE.search(item["clause"]))
            return "supported", item["quote"], "demonstrated_after_historical_gap", "Later demonstrated experience follows an explicitly historical lack of experience."
        return "insufficient_information", supported[0]["quote"], "conflicting_mentions", "Candidate text contains both negated and positive skill claims; proficiency needs review."
    if supported:
        item = supported[0]
        return "supported", item["quote"], item["type"], "Candidate describes use or demonstrated work; proficiency level still needs review."
    if negated and declared:
        return "insufficient_information", negated[0]["quote"], "conflicting_declaration_and_negation", "A declared skill conflicts with explicit negation in the candidate text."
    if negated:
        return "not_detected", negated[0]["quote"], "explicit_negation", "Candidate text explicitly negates experience or proficiency."
    if declared:
        return "supported", f"Declared skill item: '{declared}'", "declared_skill_token", "The profile lists this skill. Ask for an example of use if proficiency matters."
    if mentions:
        item = mentions[0]
        note = {
            "learning_intent": "Learning intent does not establish current proficiency.",
            "prospective_use": "Proposed or hypothetical use does not establish candidate experience.",
            "quoted_mention": "Quoted text is not treated as evidence of the candidate's own experience.",
            "third_party_experience": "Experience attributed to another person or organization is not candidate evidence.",
            "conflicting_mentions": "Candidate text contains conflicting skill claims; proficiency needs review.",
        }.get(item["type"], "A bare mention does not establish candidate experience or proficiency.")
        return item["status"], item["quote"], item["type"], note
    return "not_detected", None, "unmentioned", "Not detected in candidate text. Absence of mention is not proof of candidate deficiency."
