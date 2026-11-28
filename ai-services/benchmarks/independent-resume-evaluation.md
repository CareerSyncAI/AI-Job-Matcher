# Independent resume challenge annotation protocol

The suite retains its original partition IDs for reproducibility. The former held-out cases `etl-delivery-control` and `stream-observability-control` informed AI13 and are now development regressions. Treat the entire former held-out partition as a preserved regression slice. The 11 attribution and duplicate controls in `tests/test_evidence_attribution.py` are distinct synthetic validation examples.

The cases are entirely synthetic and provisionally annotated by one author. Each requisition and its three resumes belong to one partition. Development and held-out pools use different jobs, profiles and text. Freeze held-out labels and score rules before comparing results. A resume or requisition derived from the same underlying text belongs in only one partition. Similar industry terminology can occur in both.

## How to annotate

1. Record the named skills that appear literally or through an unambiguous alias. For extraction scoring, assess the listed skill vocabulary for that requisition. Record extras separately during human review. Appearance and proficiency are separate questions.
2. Label each skill requirement `supported`, `insufficient_information` or `not_detected`. A personal work or project action with the named skill is demonstrated evidence. A complete item in the structured skill list is declared evidence. A keyword in prose, learning intent, a third-party statement or ambiguous context does not establish personal use. Preserve explicit denial as a distinct reason from absence. A related technology supports topical transfer while the target skill remains undetected. Section headings and source spans establish provenance. Preserve case for quoted text.
3. Record professional months by merging dated employment intervals and taking the elapsed-month union. Count internships, academic projects and unsupported seniority claims separately from verified professional tenure. Unknown dates leave tenure unverified.
4. Compare qualification only within the same requisition. Give clear required evidence priority over adjacent or preferred-only experience. Topical comparisons ask which profile addresses similar work, including genuine transfer. Leave unclear pairs unlabeled. These are text-based comparisons and do not establish hiring suitability.
5. Ask a second reviewer to label independently before comparing. Reconcile disagreements by citing source spans and save both originals. Open production evaluation requires independent reviewed data and a separate holdout.

## Reviewer worksheet

Copy one row per skill and one row per ordering decision. Refer to the stable profile and requisition IDs in the fixture.

| Case ID | Requisition ID | Requirement and priority | Expected skill entity | Evidence category | Reason and exact source span | Professional months and intervals | Higher ID | Lower ID | Topical or qualification | Reviewer and adjudication |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | | | | |

Run `python benchmarks/run_challenge.py --split development` or `--split held_out` in the AI Services environment with the pinned model cached. The original and expanded regression sets remain available through the default command and `--expanded`.
