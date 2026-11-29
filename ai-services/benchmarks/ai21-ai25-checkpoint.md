# AI21–AI25 development checkpoint

The hardening worktree was recreated from AI20, `cc4e4446b45cf59f24683da37603604c1893ecd6`. The local worktree registry, refs and reflogs and the remote branch check yielded no recoverable AI21–AI25 changes. AI20 remains the source for the previous suite and benchmark results. [AI20 checkpoint](final-intelligence-checkpoint.md)

## AI21 and AI22. Cross-domain evaluation and evidence

The fixture has 15 synthetic resumes and five new requisitions covering facilities, market research, supplier quality, procurement and workforce training. Cases and expected labels were written before evaluating AI20 on the slice. They are now development regressions for AI22. The reference labels cover a focal skill per profile, so extraction counts do not describe all entities in those resumes. Topical comparisons prioritize relevance of described activities to the role. Qualification comparisons separately require candidate-owned evidence for the specified skill. The sample has no external annotators or hiring outcomes. [Fixture](../fixtures/evaluation/ai21_generalization.json)

| Measure | AI20 | AI22 |
| --- | ---: | ---: |
| Focal extraction TP / TN / FP / FN | 5 / 7 / 1 / 2 | 7 / 8 / 0 / 0 |
| Exact skill evidence statuses | 12/15 | 15/15 |
| Hypothetical claims incorrectly credited as supported | 2 | 0 |
| Lexical qualification comparisons, mandatory evidence first | 4/5 | 5/5 |

Context for ambiguous prose aliases now comes from the same clause. Exact items in the skills section can still use broader resume cues, and a standalone Airflow item there counts as a declared entity. Ordinary ventilation airflow on the fixture no longer maps to Apache Airflow. The Machine Learning taxonomy entry recovers the two entity mentions on the new slice. Extraction can detect a skill mentioned in a proposal. Match evidence classifies recognizable hypothetical or planned action as insufficient information. Long evidence quotes keep the actual matched text in view and remain verbatim.

## AI23. Shadow semantic comparison

The runner compares the same profile and job fields with lexical cosine, pinned MiniLM cosine, fixed equal fusion and a pairwise cascade. The cascade uses fusion only for lexical score gaps at or below 0.10 after comparing the evidence gate where applicable. Topical comparisons have no evidence gate. Qualification comparisons apply the same mandatory-evidence gate to all methods.

| Method | Topical | Qualification |
| --- | ---: | ---: |
| Lexical | 5/10 | 5/5 |
| MiniLM | 6/10 | 5/5 |
| Equal fusion | 5/10 | 5/5 |
| Lexical cascade | 5/10 | 5/5 |

The cascade would request dense scores for one of 15 comparisons and two of 15 unique profile–job inputs. This count comes from replaying decisions against scores computed for all profiles and is not latency evidence. The cascade offered no accuracy gain here and remains benchmark-only. These labels are too few to support ranking changes.

## AI24. CPU processing

Evidence evaluation splits the profile into sentences once and reuses the prepared declared skill list across required and preferred skills. Dense inference encodes each exact repeated candidate window once per request, then restores the original row positions before pooling so repeated windows retain their influence. A counting-model regression checks three processed windows, two encoded windows and repeated-call score equality. Candidate vectors stay request-local.

A duplicate-heavy CPU probe used the cached `sentence-transformers/all-MiniLM-L6-v2` snapshot at `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, Python 3.11.9, PyTorch 2.14.1+cpu and two OpenMP and MKL threads. Across five alternating warm measurements, encoding 12 windows took a 335.15 ms median and encoding the four distinct windows took 111.81 ms. Restoring the original row order gave a maximum absolute vector delta of 0.0. This is an encoder-only measurement on deliberately repetitive input.

## AI25. Verification and reproduction

The AI-service closure suite passed all 200 tests in 13.97 seconds. It emitted five warnings from the existing TestClient, HTTP status and duplicate-archive paths. Ruff passed across AI-service source, tests and benchmarks. Git whitespace validation passed.

From `ai-services`, run `python -m benchmarks.run_ai21 --lexical-only` for the fresh extraction, evidence and lexical checks. Omit `--lexical-only` with the pinned snapshot already cached and `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`. To reproduce the AI20 comparison, run the same harness through `runpy.run_path` from an AI20 checkout or export with `--lexical-only` in `sys.argv`. This executes the new fixture against AI20's runtime.

The established AI20 benchmark matrix, real-resume validation, backend integration and hosted CI were deferred. Rule-based context remains sensitive to ambiguous phrasing, and the shadow results are limited to the synthetic comparisons.
