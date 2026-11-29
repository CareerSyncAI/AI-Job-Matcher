# ATS recommendation matrix

The dedicated backend smoke benchmark calls the current ATS analyzer read-only on seven synthetic inputs. These findings concern extracted text and rules. Ratings of visual appearance require a separate document-level review.

| Scenario | Observed | Proposed backend regression |
| --- | --- | --- |
| Fresher with academic project and coursework | The backend misses the coursework heading and counts “Selected” as an action verb. | Add `Selected Coursework` as education. Collect verbs from accomplishment lines. Label project evidence as project work and keep employment optional for a fresher. |
| Unheaded finance accomplishments | Accounting advice uses appropriate domain examples. The missing-heading feedback is conditional. | Keep the conditional copy and verify the unheaded text still returns financial evidence. |
| Clinical workload | “Documented patient care for 24 patients” produces zero metrics. | Recognize an explicit patient-count unit in a work or project clause with a candidate action. |
| Claimed seniority | “Claims 12 years of project management” produces one impact metric. | Exclude year-tenure expressions from impact counts. Apply separately verified dated tenure when available. |
| Keyword list | Repeated skills produce neither an action nor an outcome. | Deduplicate canonical skills. Keep declared-only competency indexing separate from work accomplishment credit. |
| Career transition | Domain-specific business advice is conditional, and generic formatting copy presumes work bullets. | When only project or summary text is available, name the available section and suggest adding a concrete responsibility or result only where accurate. |
| Short marketing resume | Campaign terminology selects domain-specific advice. The backend misses `Campaign Experience`. | Add the heading alias. Keep short or partial extraction feedback separate from content weaknesses. |

The proposed implementation in `backend/app/services/ats_analyzer.py` derives action-verb and metric inputs from non-heading experience and project lines. For headed input, exclude contact, skills and education from the impact calculation. For truly unheaded input, retain bounded prose and label confidence lower. Count a numeric amount only when its unit and action appear in the same clause. Deduplicate equivalent normalized clauses. Preserve the ATS response schema and component weights during the initial regression review. Use outcomes and numbers supplied by the candidate.

AI Services recognizes additional coursework, campaign, consulting, capstone and clinical rotation headings. Entity extraction excludes accompanying project-only raw dates from professional tenure without an explicit work boundary. Project text continues to support skill extraction.

## Backend e0cd142 follow-up

The published analyzer at `e0cd1426468234efe208b6efef590bfc4332b954` has the same impact behavior as the original review. The isolated export's owned handoff benchmark produced these results.

| Control | Expected metrics | Observed |
| --- | ---: | ---: |
| Undated 12-year claim | 0 | 1 |
| Explicit 24-patient workload | 1 | 0 |
| Financial recovery and percentage improvement | 2 | 2 |
| Software version and employment dates | 0 | 0 |
| Percentage improvement in processing time | 1 | 1 |

The two open rows are observations against expected behavior. The paired positive and negative controls assert their expected counts. Re-run the matrix against the next published ATS revision.
