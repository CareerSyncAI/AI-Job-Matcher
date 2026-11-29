"""Evaluate a new synthetic cross-domain slice and a pairwise shadow cascade."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from src.extractors.skill_extractor import SkillExtractor
from src.parsers.section_detector import SectionDetector
from src.similarity.baseline_matcher import BaselineSemanticMatcher
from src.similarity.embedding_matcher import SentenceEmbeddingMatcher

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "evaluation" / "ai21_generalization.json"
LEXICAL_MARGIN = 0.10


def _order(left: tuple, right: tuple) -> str:
    if left == right:
        return "tie"
    return "correct" if left > right else "reversed"


def evaluate(lexical_only: bool = False) -> dict[str, Any]:
    extractor = SkillExtractor()
    sections = SectionDetector()
    lexical = BaselineSemanticMatcher()
    dense = None if lexical_only else SentenceEmbeddingMatcher(fallback_enabled=False)
    extraction = dict.fromkeys(("tp", "tn", "fp", "fn"), 0)
    evidence_errors: dict[str, dict[str, str]] = {}
    extraction_errors = []
    comparisons: dict[str, dict[str, list[str]]] = {"topical": {}, "qualification": {}}
    profile_count = 0
    cascade_pairs = 0
    cascade_profiles = 0
    for group in json.loads(FIXTURE.read_text(encoding="utf-8")):
        job = group["job"]
        required = job["required_skills"][0]
        scores = {}
        for case in group["cases"]:
            profile_count += 1
            case_key = f"{group['id']}/{case['id']}"
            profile = {"sections": sections.split_sections(case["resume"])}
            detected = {item["canonical_name"] for item in extractor.extract_from_sections(profile["sections"])}
            actual = required in detected
            outcome = {
                (True, True): "tp", (False, False): "tn", (True, False): "fp", (False, True): "fn",
            }[actual, case["extract"]]
            extraction[outcome] += 1
            if actual != case["extract"]:
                extraction_errors.append(case_key)

            result = lexical.match(profile, job)
            [row] = result.evidence_breakdown
            if row["status"] != case["evidence"]:
                evidence_errors[case_key] = {"expected": case["evidence"], "actual": row["status"]}
            dense_score = 0.0
            if dense:
                diagnostics = dense.match(profile, job).diagnostics
                dense_score = diagnostics["unclamped_raw_cosine"]
            scores[case["id"]] = (row["status"] == "supported", result.raw_similarity, dense_score)

        dense_cases = set()
        for task in comparisons:
            for higher, lower in group[task]:
                higher_supported, higher_lexical, higher_dense = scores[higher]
                lower_supported, lower_lexical, lower_dense = scores[lower]
                hi_gate = (higher_supported,) if task == "qualification" else ()
                lo_gate = (lower_supported,) if task == "qualification" else ()
                key = f"{group['id']}/{higher}>{lower}"
                decisions = {"lexical": (higher_lexical, lower_lexical)}
                if dense:
                    fusion = ((higher_lexical + higher_dense) / 2, (lower_lexical + lower_dense) / 2)
                    use_dense = hi_gate == lo_gate and abs(higher_lexical - lower_lexical) <= LEXICAL_MARGIN
                    decisions.update({
                        "minilm": (higher_dense, lower_dense),
                        "equal_fusion": fusion,
                        "lexical_cascade": fusion if use_dense else decisions["lexical"],
                    })
                    if use_dense:
                        cascade_pairs += 1
                        dense_cases.update((higher, lower))
                for method, (hi, lo) in decisions.items():
                    outcome = _order((*hi_gate, hi), (*lo_gate, lo))
                    comparisons[task].setdefault(method, {}).setdefault(outcome, []).append(key)
        cascade_profiles += len(dense_cases)

    return {
        "profiles": profile_count,
        "extraction": extraction,
        "extraction_errors": extraction_errors,
        "evidence_exact": profile_count - len(evidence_errors),
        "evidence_errors": evidence_errors,
        "ordering": comparisons,
        "dense": {
            "measured_profiles": profile_count,
            "cascade_profiles": cascade_profiles,
            "cascade_pairs": cascade_pairs,
        } if dense else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lexical-only", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.lexical_only), indent=2))


if __name__ == "__main__":
    main()
