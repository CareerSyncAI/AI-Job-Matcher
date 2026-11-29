"""Extract self-reported degrees and credential status from their resume sections."""

from __future__ import annotations

import re
from datetime import date
from typing import Any

_DEGREES = [
    ("Doctorate", r"ph\.?d\.?|doctorate|doctor\s+of\s+philosophy"),
    ("Master", r"master(?:['’]?s)?(?:\s+of\s+(?:science|arts|technology|engineering|business administration))?|m\.?(?:sc|tech|ba|s|e)\.?"),
    ("Bachelor", r"bachelor(?:['’]?s)?(?:\s+of\s+(?:science|arts|technology|engineering|business administration))?|b\.?(?:sc|tech|s|e|a)\.?"),
    ("Associate", r"associate(?:['’]?s)?(?:\s+of\s+(?:science|arts|applied science))?"),
    ("Diploma", r"diploma"),
]
_DEGREE = re.compile(
    "|".join(rf"(?P<{level}>{pattern})(?![\w])" for level, pattern in _DEGREES),
    re.IGNORECASE,
)
_FIELD = {
    "cs": "Computer Science", "computer science": "Computer Science",
    "it": "Information Technology", "information technology": "Information Technology",
    "software engineering": "Software Engineering", "data science": "Data Science",
    "electrical engineering": "Electrical Engineering", "electronics": "Electronics",
    "mechanical engineering": "Mechanical Engineering", "civil engineering": "Civil Engineering",
    "accountancy": "Accounting", "accounting": "Accounting", "finance": "Finance",
    "nursing": "Nursing", "public health": "Public Health", "applied computing": "Applied Computing",
}
_SPECIALIZED_DEGREES = {
    "master of public health": ("Master", "Public Health"),
    "master of business administration": ("Master", "Business Administration"),
    "mba": ("Master", "Business Administration"),
    "bachelor of nursing": ("Bachelor", "Nursing"),
    "bachelor of accountancy": ("Bachelor", "Accounting"),
}
_INSTITUTION = re.compile(r"\b(?:university|college|institute|polytechnic|academy|school of)\b", re.IGNORECASE)
_PENDING = re.compile(
    r"\b(?:in progress|pursuing|expected|anticipated|candidate for|studying (?:for|toward)|"
    r"planned|intend(?:s)? to|preparing for|target(?:ing)?|scheduled|ongoing|"
    r"currently studying|working toward(?:s)?)\b",
    re.IGNORECASE,
)
_INCOMPLETE = re.compile(r"\b(?:incomplete|not (?:completed|awarded|earned|certified|issued)|withdrew|no degree)\b", re.IGNORECASE)
# A token match always consumes its entire whitespace run. Delimiter checks
# run at token boundaries and never restart inside a whitespace run.
_LAYOUT_TOKEN = re.compile(r"\s+|[,|;•(]")
_WHITESPACE_RUN = re.compile(r"\s+")
_DEGREE_LABEL_SUFFIX = re.compile(r"\d{4}\b|expected\b|in progress\b|not awarded\b|incomplete\b", re.IGNORECASE)
_ENROLLMENT = re.compile(r"\b(?:enrolled|admitted|matriculated)\b", re.IGNORECASE)
_AWARDED = re.compile(r"\b(?:earned|graduated|awarded|conferred|completed)\b", re.IGNORECASE)
_QUOTED_DEGREE = re.compile(r"^(?:the |my )?(?:vendor|client|colleague|team)\b|^(?:no|without)\s+", re.IGNORECASE)
_YEAR = r"(?:19|20)\d{2}"
_DATE_TAIL = re.compile(rf"\b(?:{_YEAR}\s*[-–—]\s*)?({_YEAR})\s*[.)]?$")
_DEGREE_FIELD = re.compile(r"^(?:degree\s+)?(?:in\s+)?([a-z][a-z &-]{0,79})$", re.IGNORECASE)
_CREDENTIAL_ALIASES = {
    "cpa": "cpa", "certified public accountant": "cpa",
    "pmp": "pmp", "project management professional": "pmp",
    "ccna": "ccna", "cisco certified network associate": "ccna",
    "bls": "bls", "basic life support": "bls",
}
_CERTIFICATION_DETAIL = re.compile(r"issued by|expires?|expired|expiry|valid until|in progress", re.IGNORECASE)
_CERTIFICATION = re.compile(r"\bcertif(?:ied|ication)\b", re.IGNORECASE)
_TRAINING = re.compile(r"\b(?:course|training|workshop|bootcamp|prep|certificate of completion)\b", re.IGNORECASE)
_ISSUER = re.compile(r"\bissued by\s+([^|;,]+)", re.IGNORECASE)
_ACTIVE = re.compile(r"^(?:active|current|valid)\s+|\((?:active|current|valid)\)|[|;]\s*(?:active|current|valid)\s*$", re.IGNORECASE)
_EXPIRY_LABEL = re.compile(r"\b(?:expires?|expiry|valid until)\b", re.IGNORECASE)
_EXPIRES = re.compile(
    rf"\b(?:expires?|expiry|valid until)\s*:?\s*(?:(?P<slash_month>\d{{1,2}})/)?"
    rf"(?P<year>{_YEAR})(?:-(?P<iso_month>\d{{2}})(?:-(?P<day>\d{{2}}))?)?(?![\w/-])",
    re.IGNORECASE,
)
_DEGREE_CONTINUATION = re.compile(rf"(?:{_YEAR}(?:\s*[-–—]\s*(?:{_YEAR}|present))?|(?:expected|anticipated|in progress)\b.*)", re.IGNORECASE)


def _space_after_dash(text: str, position: int) -> re.Match[str] | None:
    if position < len(text) and text[position] in "-–—":
        return _WHITESPACE_RUN.match(text, position + 1)
    return None


def _degree_parts(text: str) -> list[str]:
    parts: list[str] = []
    start = 0
    for token in _LAYOUT_TOKEN.finditer(text):
        left, right = token.span()
        if left < start or token[0] == "(":
            continue
        if token[0][0].isspace():
            gap = _space_after_dash(text, right)
            if gap is None:
                continue
            right = gap.end()
            if right < len(text) and text[right].isdecimal():
                # Preserve the prior delimiter behavior for a date preceded
                # by multiple layout spaces.
                right -= 1
                if right == gap.start():
                    continue
        parts.append(text[start:left])
        start = right
        if len(parts) == 4:
            break
    parts.append(text[start:])
    return parts


def _degree_label(text: str) -> str:
    for token in _LAYOUT_TOKEN.finditer(text):
        if token[0] == "(":
            return text[:token.start()].rstrip().strip(" -–—")
        if token[0][0].isspace() and _DEGREE_LABEL_SUFFIX.match(text, token.end()):
            return text[:token.start()].strip(" -–—")
    return text.strip(" -–—")


def _certification_name(text: str) -> str:
    for token in _LAYOUT_TOKEN.finditer(text):
        if token[0] in "|;(":
            return text[:token.start()].strip(" ,")
        if token[0][0].isspace():
            gap = _space_after_dash(text, token.end())
            if _CERTIFICATION_DETAIL.match(text, token.end()) or (
                gap is not None and _CERTIFICATION_DETAIL.match(text, gap.end())
            ):
                return text[:token.start()].strip(" ,")
    return text.strip(" ,")


def degree_requirement(label: str) -> tuple[str, str | None] | None:
    """Recognize a standalone degree requirement and optional specialization."""
    text = re.sub(r"^(?:a|an)\s+", "", label.strip(), flags=re.IGNORECASE)
    if specialized := _SPECIALIZED_DEGREES.get(text.casefold()):
        return specialized
    match = _DEGREE.match(text)
    if not match or match.lastgroup is None:
        return None
    field = text[match.end():].strip(" .")
    if field.casefold() in {"", "degree"}:
        return match.lastgroup, None
    field_match = _DEGREE_FIELD.fullmatch(field)
    if not field_match:
        return None
    value = field_match[1].casefold()
    if value not in _FIELD and not re.match(r"(?:degree\s+)?in\s+", field, re.IGNORECASE):
        return None
    return match.lastgroup, _FIELD.get(value, field_match[1])


def certification_key(label: str) -> str | None:
    """Recognize explicit credentials and a small set of standard equivalents."""
    name = " ".join(label.casefold().strip(" .").split())
    base = re.sub(r"(?:^certification in | certification$)", "", name)
    if base in _CREDENTIAL_ALIASES:
        return _CREDENTIAL_ALIASES[base]
    if _CERTIFICATION.search(name) and not _TRAINING.search(name) and base != "certification":
        return base
    return None


def is_known_certification(key: str) -> bool:
    return key in _CREDENTIAL_ALIASES.values()


def _expiry_status(expires: re.Match[str], today: date) -> str:
    raw_month = expires["iso_month"] or expires["slash_month"]
    year = int(expires["year"])
    if expires["iso_month"] and expires["slash_month"]:
        return "validity_uncertain"
    if raw_month is None:
        return "expired" if year < today.year else "current" if year > today.year else "validity_uncertain"
    try:
        expiry = date(year, int(raw_month), int(expires["day"] or 1))
    except ValueError:
        return "validity_uncertain"
    if expires["day"]:
        return "expired" if expiry < today else "current"
    month = (expiry.year, expiry.month)
    current = (today.year, today.month)
    return "expired" if month < current else "current" if month > current else "validity_uncertain"


class EducationExtractor:
    """Extract claimed qualifications with source text and completion or validity signals."""

    def extract(self, education_text: str) -> list[dict[str, Any]]:
        public_fields = ("institution", "degree_level", "degree_name", "field_of_study", "graduation_year")
        return [
            {key: entry[key] for key in public_fields}
            for entry in self.reported_degrees(self.degrees(education_text))
        ]

    @staticmethod
    def reported_degrees(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        # The ingestion worker consumes the first entry as its highest degree.
        order = {"Doctorate": 0, "Master": 1, "Bachelor": 2, "Associate": 3, "Diploma": 4}
        return sorted(
            (row for row in rows if row["status"] == "reported"),
            key=lambda row: order[row["degree_level"]],
        )

    def degrees(self, education_text: str) -> list[dict[str, Any]]:
        rows = []
        lines = (education_text or "").splitlines()
        for index, line in enumerate(lines):
            text = line.strip()
            if _QUOTED_DEGREE.search(text):
                continue
            # The degree label precedes institution, dates and explicit status.
            parts = _degree_parts(text.lstrip("-•* "))
            degree_label = _degree_label(parts[0])
            label = re.sub(r"^(?:earned|completed|pursuing)\s+", "", degree_label, flags=re.IGNORECASE)
            parsed = degree_requirement(label)
            if not parsed:
                continue
            level, field = parsed
            institution = next((part.split("(", 1)[0].strip() for part in parts[1:] if _INSTITUTION.search(part)), None)
            for continuation in lines[index + 1:index + 3]:
                following = continuation.strip()
                if not institution and _INSTITUTION.search(following) and not _DEGREE.match(following):
                    institution = following.split("(", 1)[0].strip()
                elif not _DEGREE_CONTINUATION.fullmatch(following):
                    break
                text += "\n" + continuation.rstrip()
            graduation = _DATE_TAIL.search(text)
            year = int(graduation[1]) if graduation else None
            status = "reported"
            if _INCOMPLETE.search(text):
                status = "incomplete"
            elif _PENDING.search(text) or re.search(r"\bpresent\b", text, re.IGNORECASE) or (year and year > date.today().year):
                status = "in_progress"
            elif _ENROLLMENT.search(text) and not _AWARDED.search(text):
                status = "in_progress"
            rows.append({
                "institution": institution,
                "degree_level": level,
                "degree_name": label,
                "field_of_study": field,
                "graduation_year": year if status == "reported" else None,
                "status": status,
                "source_text": text,
            })
        return rows

    def certifications(self, certification_text: str) -> list[dict[str, Any]]:
        rows = []
        today = date.today()
        for line in (certification_text or "").splitlines():
            text = line.strip()
            name = _certification_name(text.lstrip("-•* "))
            name = re.sub(r"^(?:earned|completed|pursuing|active|current|valid)\s+", "", name, flags=re.IGNORECASE)
            if _QUOTED_DEGREE.search(text):
                continue
            if _TRAINING.search(text):
                kind, status, key = "training", "course_listed", None
            elif key := certification_key(name):
                kind, status = "certification", "reported"
            else:
                continue
            issuer = _ISSUER.search(text)
            expires = _EXPIRES.search(text)
            if kind == "certification":
                if _INCOMPLETE.search(text) or _PENDING.search(text) or re.search(r"\bexam\b", name, re.IGNORECASE):
                    status = "in_progress"
                elif re.search(r"\b(?:expired|lapsed|inactive)\b", text, re.IGNORECASE):
                    status = "expired"
                elif expires:
                    status = _expiry_status(expires, today)
                elif _EXPIRY_LABEL.search(text):
                    status = "validity_uncertain"
                elif _ACTIVE.search(text):
                    status = "current"
            rows.append({
                "name": name, "key": key, "kind": kind, "status": status,
                "issuer": issuer[1].strip() if issuer else None,
                "source_text": text,
            })
        return rows
