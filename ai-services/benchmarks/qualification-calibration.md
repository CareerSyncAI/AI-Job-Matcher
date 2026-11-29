# Qualification ranking and display calibration

The frozen baseline is `d09a0c6`. The 41-profile challenge is a regression set. The 30-pair benchmark has a 15-pair development partition and a separate 15-pair held-out partition. The 120-pair pilot has 48 development pairs and 72 held-out pairs, grouped by distinct requisitions. All three sets use synthetic or curated labels.

| Expanded challenge comparison | Cause of display-order reversal |
| --- | --- |
| API direct vs mandatory-absent | The profile missing FastAPI repeats terms from the job. Lexical relevance does not verify the mandatory framework. |
| Platform direct vs orchestration transfer | The transfer profile has related ECS work and preferred Terraform evidence. These are valuable signals alongside the separate missing Kubernetes requirement. |
| Ward direct vs keyword list | Repeated terms raise topical overlap. The skills named in the list lack a demonstration or structured declaration. |
| Risk direct vs inflated tenure | An undated 12-year claim and overlapping project vocabulary raise similarity despite explicit denial of risk management. |

The four pairs have distinct required-evidence outcomes. The benchmark's existing mandatory-first control orders all four correctly. There is no education distinction to resolve these pairs. Date-derived tenure and education sufficiency belong in qualification assessment. Keep the lexical display index as cosine on a 0–100 scale and show the evidence and its provenance separately.

The frozen ablation recomputes raw cosine, the current displayed value, and the pre-AI3 capped transform on identical profiles. Held-out Spearman is .8774 for both raw and display and .8946 for the capped transform. Pairwise accuracy is 85.71% in all three views. The capped transform changes tie ranks, including turning different strong lexical scores into the same displayed value. Removing profile sections reproduces the same results on these 30 pairs. This establishes the source of the numerical regression and provides no basis for reinstating the ceiling or interpreting the index as a probability.

## Application consumers at feature freeze

In backend `e0cd142`, the recruiter list in `backend/app/api/v1/applications.py` sorts with `candidate_card_rank_key`. The key prioritizes required-evidence coverage and then the deterministic evaluation. Required transfer is incomplete direct coverage and can earn partial component credit. Preferred misses do not lower the required-coverage tier. When configured for AI Service diagnostics, `AIServiceDiagnosticMatcher` returns the baseline scoring result with extra diagnostics. The MiniLM and AI Services lexical indices do not determine recruiter order.

In frontend `80efa6e`, the candidate match-results page reads `overall_match_score` and labels it a deterministic match index. It shows transferable skills separately and uses the required flags from `skill_evidence` to identify mandatory gaps. The compact “All met” label has a presentation edge case: it checks the intersection of `missing_skills` and required flags. A transferable required item can be outside that intersection. A required item without complete metadata can also disappear from the count.

Keep the score scale. Use the backend-provided order and evidence rationale for recruiter candidates. For the candidate summary, reserve “All met” for complete metadata and direct evidence for every mandatory item. Show “Transferable evidence” and “Required evidence unavailable” for their respective states. Keep confirmed gaps distinct from missing information. If a diagnostic similarity is exposed, label it “Text similarity” on a 0–100 index and keep it separate from the composite match index and coverage tier.

For a coordinated backend experiment, use confirmed required gaps and incomplete mandatory evidence as explicit coverage tiers, then retain the existing deterministic skills, tenure, education and relevance components within each tier. Preserve existing response status categories and distinguish documented use, declared-only skills, transfer and absent evidence in claims. Evaluate ranking changes in a shadow comparison before changing recruiter ordering.
