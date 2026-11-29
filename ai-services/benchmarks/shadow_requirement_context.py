"""Small shadow comparison of whole-profile and work-line MiniLM relevance."""

from __future__ import annotations

import json

from src.similarity.embedding_matcher import SentenceEmbeddingMatcher
from src.similarity.evidence import evaluate_skill_evidence

# Each tuple gives a requirement, a more relevant work line, a less relevant one
# and unrelated resume context. Relevance labels compare the lines only.
CONTROLS = (
    ("Kubernetes", "Operated Kubernetes clusters and configured pod autoscaling.",
     "Operated AWS ECS and configured task autoscaling.", "Coordinated staffing and vendor contracts."),
    ("Terraform", "Maintained Terraform modules for provisioning subnets.",
     "Maintained CloudFormation templates for provisioning subnets.", "Designed employee surveys and reported results."),
    ("Electronic Health Records", "Used electronic health records to update patient charts.",
     "Updated patient charts in a paper filing system.", "Ran the ward inventory and ordered supplies."),
    ("Apache Kafka", "Maintained broker replication for a streaming event bus.",
     "Compiled records and processed statutory filings every month.", "Created slide decks for new employees."),
    ("Power BI", "Built interactive reporting dashboards in Tableau for operations.",
     "Ordered mechanical parts and organized receiving at the warehouse.", "Managed supplier invoices and reconciled transfers."),
    ("Payroll", "Reconciled employee compensation and verified pay disbursements.",
     "Organized patient appointments in the clinic.", "Operated refrigeration equipment and filed inspection logs."),
)


def main() -> None:
    model = SentenceEmbeddingMatcher(fallback_enabled=False)._ensure_model_loaded()
    texts = {}
    for required, higher, lower, noise in CONTROLS:
        for text in (f"Experience with {required}", higher, lower, f"{higher} {noise}", f"{lower} {noise}"):
            texts[text] = None
    vectors = dict(zip(texts, model.encode(list(texts), normalize_embeddings=True, show_progress_bar=False), strict=True))
    results = []
    for required, higher, lower, noise in CONTROLS:
        query = vectors[f"Experience with {required}"]
        full_margin = float((vectors[f"{higher} {noise}"] - vectors[f"{lower} {noise}"]) @ query)
        work_margin = float((vectors[higher] - vectors[lower]) @ query)

        def evidence(line: str, requirement: str = required, summary: str = noise) -> str:
            [row] = evaluate_skill_evidence(
                {"sections": {"summary": summary, "experience": line}},
                {"required_skills": [requirement]},
            )["evidence_breakdown"]
            return row["status"]

        results.append({
            "requirement": required,
            "whole_profile_margin": round(full_margin, 4),
            "work_line_margin": round(work_margin, 4),
            "higher_evidence": evidence(higher),
            "lower_evidence": evidence(lower),
        })
    print(json.dumps({
        "encoded_texts": len(texts),
        "whole_profile_correct": sum(row["whole_profile_margin"] > 0 for row in results),
        "work_line_correct": sum(row["work_line_margin"] > 0 for row in results),
        "pairs": results,
    }, indent=2))


if __name__ == "__main__":
    main()
