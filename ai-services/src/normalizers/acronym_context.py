"""Context rules shared by resume extraction and matching evidence."""

import re

from src.normalizers.taxonomy import AMBIGUOUS_SKILLS


def _context_pattern(cue: str) -> str:
    prefix = r"(?<!\w)" if cue[0].isalnum() else ""
    suffix = r"(?!\w)" if cue[-1].isalnum() else ""
    # Accounting context often appears with plural invoice references.
    return prefix + re.escape(cue) + ("s?" if cue == "invoice" else "") + suffix


ACRONYM_CONTEXT = {
    alias: re.compile("|".join(_context_pattern(cue) for cue in rule["contexts"]), re.IGNORECASE)
    for alias, rule in AMBIGUOUS_SKILLS.items()
    if len(alias) <= 3
}
_UNRELATED_EXPANSIONS = {
    "ap": re.compile(r"\s+(?:physics|chemistry|biology|calculus|statistics|history|english|psychology|exam|course)\b", re.IGNORECASE),
    "ar": re.compile(r"\s+(?:filters?|overlays?|headsets?)\b", re.IGNORECASE),
}
PROSE_BOUNDARY = re.compile(r"[;\n]+|(?<=[.!?])\s+|(?<=\s)(?:but|however|whereas|although)(?=\s)", re.IGNORECASE)


def acronym_in_context(alias: str, clause: str, end: int) -> bool:
    """Resolve an acronym using nearby domain cues and known incompatible senses."""
    unrelated = _UNRELATED_EXPANSIONS.get(alias)
    return not (unrelated and unrelated.match(clause, end)) and bool(ACRONYM_CONTEXT[alias].search(clause))
