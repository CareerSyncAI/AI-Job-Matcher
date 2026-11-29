"""Extract dated employment and merge overlapping professional periods."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from src.parsers.section_detector import resolve_section_heading

_MONTHS = "january february march april may june july august september october november december".split()
_MONTH_MAP = {alias: index for index, month in enumerate(_MONTHS, 1) for alias in (month, month[:3])}
_MONTH_MAP["sept"] = 9
_YEAR = r"(?:19|20)\d{2}"
_MONTH = "|".join(sorted(_MONTH_MAP, key=len, reverse=True))
_DATE = rf"(?:(?:{_MONTH})\.?[ \t\u00a0]+{_YEAR}|\d{{1,2}}/(?:{_YEAR}|\d{{2}})|{_YEAR})"
DATE_RANGE_PATTERN = re.compile(
    rf"(?<![\w/])({_DATE})[ \t\u00a0]*(?:[-–—]|to|until)[ \t\u00a0]*({_DATE}|present|current|now)(?![\w/])",
    re.IGNORECASE,
)
_ROLE_SEPARATOR = re.compile(r"(?<=[ \t])(?:at|@|\|)(?=[ \t])|,", re.IGNORECASE)
_NON_EMPLOYMENT = re.compile(
    r"^(?:i\s+)?(?:career break|employment gap|sabbatical|parental leave|academic project|personal project|"
    r"capstone|coursework|planned|upcoming|built|created|developed|deployed|used|worked with|implemented|led)\b",
    re.IGNORECASE,
)
_INTERN = re.compile(r"\b(?:intern|internship|trainee)\b", re.IGNORECASE)


def _date(value: str, *, latest: bool = False) -> tuple[datetime | None, str]:
    if re.fullmatch(_YEAR, value):
        return datetime(int(value), 12 if latest else 1, 1), value
    if "/" in value:
        month, year = map(int, value.split("/"))
        if year < 100:
            year += 2000 if year < 50 else 1900
    else:
        name, raw_year = value.lower().split()
        month, year = _MONTH_MAP[name.rstrip(".")], int(raw_year)
    if not 1 <= month <= 12:
        return None, value
    return datetime(year, month, 1), f"{year:04d}-{month:02d}"


def parse_date_range(match: re.Match[str], as_of: datetime) -> tuple[datetime, datetime, str, str | None] | None:
    """Return conservative bounds and preserve the reported date precision."""
    raw_start, raw_end = match.groups()
    start, start_label = _date(raw_start, latest=True)
    end, end_label = (as_of, None) if raw_end.casefold() in {"present", "current", "now"} else _date(raw_end)
    if start is None or end is None or end.year < start.year or end > as_of:
        return None
    year_only = len(start_label) == 4 or (end_label is not None and len(end_label) == 4)
    if start > end and not year_only:
        return None
    return start, end, start_label, end_label


def elapsed_months(start: datetime, end: datetime) -> int:
    return (end.year - start.year) * 12 + end.month - start.month


def merged_months(intervals: list[tuple[datetime, datetime]], *, minimum: int = 0) -> int:
    """Count overlapping time once and exclude gaps between separate periods."""
    merged: list[tuple[datetime, datetime]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            previous_start, previous_end = merged[-1]
            merged[-1] = (previous_start, max(end, previous_end))
        else:
            merged.append((start, end))
    return sum(max(minimum, elapsed_months(start, end)) for start, end in merged)


def _heading(line: str) -> str | None:
    return resolve_section_heading(re.split(r"[:：]", line, maxsplit=1)[0])


class ExperienceExtractor:
    """Extract roles and conservatively estimate tenure from dated entries."""

    def extract(self, experience_text: str, *, require_role_header: bool = False) -> dict[str, Any]:
        lines = [line.strip() for line in (experience_text or "").splitlines() if line.strip()]
        entries: list[dict[str, Any]] = []
        intervals: list[tuple[datetime, datetime]] = []
        as_of = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        in_experience = True
        for index, line in enumerate(lines):
            if heading := _heading(line):
                in_experience = heading == "experience"
                continue
            if not in_experience:
                continue
            bullet = line.startswith(("-", "•", "*"))
            line = line.lstrip("-•* ") if bullet else line
            match = DATE_RANGE_PATTERN.search(line)
            if not match or DATE_RANGE_PATTERN.search(line, match.end()):
                continue
            prefix, suffix = line[:match.start()], line[match.end():].strip()
            if suffix.strip(")] ") and (prefix.strip("([ ") or not suffix.startswith(("|", "-", "–", "—"))):
                continue
            header = (prefix + suffix).strip(" \t|-–—()[]")
            if not header and index and not _heading(lines[index - 1]):
                header = lines[index - 1]
            cited_header = header.lstrip("-•* ")
            if not cited_header or _NON_EMPLOYMENT.match(cited_header) or DATE_RANGE_PATTERN.search(cited_header):
                continue
            if (require_role_header or bullet or header != cited_header) and not _ROLE_SEPARATOR.search(cited_header):
                continue
            if not (dates := parse_date_range(match, as_of)):
                continue

            start, end, start_label, end_label = dates
            title, *organization = _ROLE_SEPARATOR.split(cited_header, maxsplit=1)
            is_intern = bool(_INTERN.search(title))
            imprecise = len(start_label) == 4 or (end_label is not None and len(end_label) == 4)
            months = max(0 if imprecise else 1, elapsed_months(start, end))
            if not is_intern and months:
                intervals.append((start, end))

            entries.append({
                "organization": organization[0].strip() if organization else "Organization",
                "role_title": title.strip(),
                "start_date": start_label,
                "end_date": end_label,
                "is_current": end_label is None,
                "is_internship": is_intern,
                "duration_months": months,
                "highlights": self._extract_highlights(lines, index + 1),
            })

        total = merged_months(intervals, minimum=1)
        return {"entries": entries, "total_experience_months": total, "total_experience_years": round(total / 12, 1)}

    def _extract_highlights(self, lines: list[str], start: int) -> list[str]:
        highlights = []
        for index in range(start, min(len(lines), start + 4)):
            line = lines[index]
            bullet = line.startswith(("-", "•", "*"))
            if _heading(line) or (not bullet and DATE_RANGE_PATTERN.search(line)):
                break
            if index + 1 < len(lines) and DATE_RANGE_PATTERN.fullmatch(lines[index + 1]):
                break
            if bullet or len(line) > 20:
                highlights.append(line.lstrip("-•* ").strip())
        return highlights[:3]
