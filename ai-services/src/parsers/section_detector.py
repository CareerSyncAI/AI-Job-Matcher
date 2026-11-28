"""Section Boundary Detector for CareerSync AI.

Identifies and partitions raw resume text into canonical semantic sections:
contact, summary, skills, experience, education, projects, certifications.
Supports clean newline headers, multi-space/tab headers, and column breaks.
"""

from __future__ import annotations

import re

SECTION_ALIASES = {
    "summary": (
        "professional summary", "summary", "profile", "about me", "objective",
        "executive summary", "career objective", "career summary", "summary of qualifications",
        "personal summary",
    ),
    "skills": (
        "skills and abilities", "skills abilities", "technical skills", "core competencies",
        "clinical skills", "skills", "competencies", "technologies", "tools and frameworks",
        "tools frameworks", "tech stack", "highlights", "key skills", "technical proficiencies",
        "core qualifications", "skills summary", "key competencies", "areas of expertise",
        "technical expertise", "languages and frameworks", "languages and technologies",
    ),
    "experience": (
        "work experience", "professional experience", "experience", "employment history", "career history",
        "work history", "career overview", "clinical experience", "relevant experience", "accounting experience",
        "professional background", "work background", "professional history", "relevant work experience",
        "career highlights", "campaign experience", "consulting experience",
    ),
    "education": (
        "education", "academic background", "educational qualifications", "academics",
        "qualifications", "academic history", "academic training", "education and training",
        "educational background", "degrees and certifications", "selected coursework",
    ),
    "projects": (
        "professional projects", "projects", "personal projects", "key projects",
        "academic projects", "portfolio", "selected projects", "technical projects",
        "project experience", "capstone projects", "clinical rotations", "academic and personal projects",
    ),
    "certifications": (
        "professional certifications", "certifications", "certificates", "licenses and certifications",
        "licenses certifications", "licenses", "accreditations", "certifications and licenses",
        "credentials", "professional licenses",
    ),
}


def _normalize_heading(value: str) -> str:
    return " ".join(re.sub(r"[^\w]+", " ", value.casefold(), flags=re.UNICODE).split())


SECTION_LOOKUP = {_normalize_heading(alias): section for section, aliases in SECTION_ALIASES.items() for alias in aliases}


def resolve_section_heading(line: str) -> str | None:
    """Return the canonical section for a standalone heading."""
    return SECTION_LOOKUP.get(_normalize_heading(line))


class SectionDetector:
    """Segments arbitrary resume text streams into semantic sections."""

    def split_sections(self, text: str) -> dict[str, str]:
        if not text or not text.strip():
            return {}

        sections: dict[str, list[str]] = {
            "contact": [],
            "summary": [],
            "skills": [],
            "experience": [],
            "education": [],
            "projects": [],
            "certifications": [],
        }

        active_section = "contact"
        content: list[str] = []
        found_heading = False
        for line in text.splitlines():
            heading, separator, inline_content = line.partition(":")
            if not separator:
                heading, separator, inline_content = line.partition("：")
            section = resolve_section_heading(heading)
            if section is None:
                content.append(line)
                continue
            found_heading = True
            sections[active_section].append("\n".join(content).strip())
            active_section = section
            content = [inline_content.strip()] if separator and inline_content.strip() else []
        if not found_heading:
            return {"summary": text.strip()}
        sections[active_section].append("\n".join(content).strip())

        # Merge and return non-empty sections
        return {
            sec: "\n\n".join(chunk for chunk in chunks if chunk)
            for sec, chunks in sections.items()
            if any(chunks)
        }
