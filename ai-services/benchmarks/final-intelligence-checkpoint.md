# CareerSyncAI intelligence checkpoint

## Feature-freeze checkpoint (AI13–AI20)

Baseline `d23473286bf164d4f3cb0cf69e66ca913ed6c194`. Runtime implementation measured at `31e66a1`. Backend consumer and cross-runtime export `e0cd1426468234efe208b6efef590bfc4332b954`. Frontend consumer `80efa6e01a5a79d022b37d0de53009da9279cd64`.

### Implemented and supported locally

- AI Services distinguishes external ownership, observation, support and collaborative candidate action. Copying structured skills into profile text and repeating matching aliases or identical narrative lines does not add candidate evidence or score input. The former Airflow and Kafka examples are development regressions. [Annotation protocol](independent-resume-evaluation.md)
- The local application uses deterministic backend qualification tiers and a weighted match index. AI Services offers deterministic sublinear TF cosine and a cached CPU MiniLM diagnostic. Both AI Services engines share evidence and uncertainty. A direct structured declaration has separate provenance from demonstrated use. Transferable backend evidence earns partial skill credit and does not satisfy direct required coverage. The candidate screen displays the backend composite index. The [consumer audit](qualification-calibration.md) documents a remaining “All met” presentation edge case.
- PDF parsing reorders pages with a stable gutter and independently recognized headings. Both generated sidebar orientations improved from zero of four expected section assignments to four of four, with order preserved inside each section. The tested one-column layout kept its right-aligned dates in place. Ambiguous layouts retain the current layout order. DOCX tables, repeated and inline headings, academic projects, clinical rotations, empty and corrupt documents, and image-only PDF warnings are covered. Scanned PDFs require searchable text or external OCR.
- MiniLM and its tokenizer load from local files only. Concurrent startup requests share the load attempt, including failure. Cached loading is lazy and the first dense request waits. Invalid embeddings and initialization or encoding failures retain deterministic fallback. Prepare the exact pinned revision before the demonstration if dense diagnostics are needed. [Windows settings and smoke test](../README.md#3-offline-model-readiness)

### Measured evaluation

Both exports used Python 3.11.9, CPU PyTorch, a pinned local MiniLM snapshot, offline Hub and Transformers flags, and two OpenMP and MKL threads. The original and expanded challenge, two independent-challenge partitions, and the 30- and 120-pair comparisons were rerun. All reference annotations are synthetic or curated. The original held-out partition is a regression slice for this round.

| Metric | AI12 baseline | Freeze |
| --- | ---: | ---: |
| Original evidence statuses | 58/58 | 58/58 |
| Expanded evidence statuses | 104/104 | 104/104 |
| Expanded skill extraction precision / recall / F1 | 1 / 1 / 1 | 1 / 1 / 1 |
| Expanded lexical topical / display qualification / mandatory-first | 20/20 · 14/18 · 18/18 | 20/20 · 14/18 · 18/18 |
| Expanded professional tenure | 5/5, 0-month MAE | 5/5, 0-month MAE |
| Independent challenge evidence statuses | 70/72 | 72/72 |
| Former held-out exact statuses | 40/42 | 42/42 |
| Former held-out skill extraction precision / recall / F1 | 1 / .8889 / .9412 | 1 / .8889 / .9412 |
| Independent challenge expected sections / exact tenure | 34/36 · 36/36 | 34/36 · 36/36 |
| Former held-out MiniLM topical / mandatory-first qualification | 14/14 · 14/14 | 14/14 · 14/14 |
| Fresh attribution and duplicate controls | 2/11 | 11/11 |
| 30-pair held-out Spearman, lexical / MiniLM | .8774 / .8552 | .8774 / .8552 |
| 120-pair held-out NDCG@5, lexical / MiniLM | .9646 / .9577 | .9646 / .9577 |
| Expanded lexical warm median / p95 | .179 / 1.148 ms | .159 / 1.059 ms |
| Expanded MiniLM warm cached median / p95 | 25.13 / 38.50 ms | 26.26 / 41.77 ms |
| Expanded MiniLM cold start plus first match | 26.21 s | 18.88 s |
| Windows peak process working set after expanded run | 507.9 MiB | 505.5 MiB |

These are local timings with 123 timed calls per expanded phase. The dense model and its revision are identical. The safetensors file is 86.7 MiB. The measured cache contains 22 job chunks, about 44.3 KiB estimated, with a process limit of 2,048 entries and 8 MiB estimated. Cache-warm and cache-cold scores and evidence agreed. The two AI Services engines produced identical evidence on every challenge profile. Further model evaluation and training are postponed. Ranking ablations and fusion remain experimental.

### Integration findings and reproduction

- The isolated latest backend reproduced **46/46** direct evidence on the extension with **46/46** correctness against the annotations. Across the expanded set, agreement was **95/104**, with AI Services exact on 104/104 and backend direct credit correct on 95/104. The independent challenge gave **68/72** direct agreement, AI exact on 72/72 and backend direct credit correct on 68/72. There were zero shared direct-credit errors observed on those fixtures. [Exact disagreement report](backend-evidence-regression.md)
- The latest backend ATS still increments the impact count for an undated 12-year claim and misses an explicit 24-patient workload. It handles the financial impact, software metadata and percentage controls. [ATS handoff](ats-recommendation-review.md)
- Full AI Services pytest passed 193 tests. The selected latest-backend export passed 82. Eight focused cross-runtime and IDE B5 tests passed, with one security timing test deselected from that focused comparison. The two ATS handoff tests passed. The offline pinned-model smoke test returned `sentence_embedding`. A deliberately empty cache returned deterministic `fallback` twice with identical scores and evidence. Ruff, Python compilation and Git whitespace checks passed.
- Integration still needs owner review of expanded evidence disagreements, the candidate required-coverage label, and the ATS findings. Existing raw extraction misses include Airflow, Kafka and Machine Learning. Rule-based attribution and ambiguous PDF layouts remain bounded capabilities. Hosted CI and CodeQL closure were outside the verified local checkpoint.
- From AI Services run `python -m pytest -q` and `python smoke_test_embedding.py` with offline settings. The existing challenge runner takes no flag for the original set, `--expanded` for 41 profiles, and `--split development` or `--split held_out` for the preserved partition IDs. The latter now reports a former-holdout regression. Use `--lexical-only` when a cached model is unavailable. The 30-pair runner is `evaluate_similarity_models.py`. For the 120-pair pilot run `evaluation/scripts/evaluate_models.py` in a temporary export with its checkout-root constant adjusted to that export. Run the owned cross-runtime and ATS tests from the isolated backend with AI Services source and fixtures present.

Freeze changes cover `ai-services/src/similarity/{evidence,baseline_matcher,embedding_matcher}.py`, `ai-services/src/parsers/pdf_parser.py`, the offline readiness, attribution and document tests, the existing challenge runner, the two owned backend benchmark tests, and the linked benchmark notes and README. The release review can list exact paths with `git diff --name-status d234732..HEAD`.

## Historical AI5–AI12 checkpoint

Baseline `d09a0c6b338ad8078863d50af4bdbbb23186dab2`. The AI5–AI11 implementation was tested at `1a7e0d2`. Baseline and final benchmark engines ran in exported trees with the same runner, fixtures, CPU flags, and cached model. The 36-profile challenge has 15 development and 21 held-out profiles partitioned by requisition. Its labels are provisional and synthetic. See the [annotation protocol and worksheet](independent-resume-evaluation.md).

## Active scoring and evidence

The AI Services lexical diagnostic computes sublinear term-frequency cosine and maps it to a 0–100 index. The dense diagnostic uses `sentence-transformers/all-MiniLM-L6-v2`, revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, 384-dimensional vectors, and chunk-level cosine pooling. These scores describe textual relevance. The backend owns authoritative coverage tiers and combines deterministic skills, experience, education, and lexical relevance.

Both diagnostics use the same evidence classifier. Action and actor context determine whether a prose mention demonstrates use. Complete structured skill items are declared evidence. Bare terms, learning statements and clearly third-party text require stronger evidence. The classifier distinguishes explicit denials, conflict and insufficient material while retaining the existing response fields. Ambiguous short abbreviations use local prose context. An exact acronym in a skills section can use broader context for entity normalization.

The comparison kept lexical cosine, MiniLM cosine and fixed equal-score fusion under the same pair labels and mandatory-first rule. Evidence-first lexical scoring reached the same qualification result as gated dense and gated fusion in the expanded and held-out sets. On the new holdout MiniLM alone ordered all topical pairs correctly. Fusion did not improve on it. The runtime retains the cached [Apache-2.0 MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). [BGE-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5) is MIT-licensed and supports Sentence Transformers. It was screened as a CPU candidate and left unevaluated because its weights were absent from the cache and the gated comparison offered no qualification benefit from another inference path. Reranking, NLI and fine-tuning remain research options for separately reviewed data.

## Quality results

| Metric | Baseline | Final |
| --- | ---: | ---: |
| Original challenge exact evidence | 58/58 | 58/58 |
| Expanded challenge exact evidence | 103/104 | 104/104 |
| Expanded supported-evidence precision / recall / F1 | .9762 / 1 / .9880 | 1 / 1 / 1 |
| Expanded skill extraction precision / recall / F1 | .9412 / 1 / .9697 | 1 / 1 / 1 |
| Expanded tenure exact / mean absolute error | 5/5 / 0 months | 5/5 / 0 months |
| Expanded lexical topical / display qualification / mandatory-first | 20/20 / 14/18 / 18/18 | 20/20 / 14/18 / 18/18 |
| Independent development exact evidence | 30/30 | 30/30 |
| Independent held-out exact evidence | 40/42 | 40/42 |
| Held-out skill extraction precision / recall / F1 | 1 / .8889 / .9412 | 1 / .8889 / .9412 |
| Held-out tenure exact / mean absolute error | 21/21 / 0 months | 21/21 / 0 months |
| Held-out recognized section attribution | 18/21 | 20/21 |
| Development recognized section attribution | 11/15 | 14/15 |
| 30-pair held-out lexical Spearman / pairwise | .8774 / 85.71% | .8774 / 85.71% |
| 30-pair held-out MiniLM Spearman / pairwise | .8552 / 92.21% | .8552 / 92.21% |
| 120-pair held-out NDCG@5, lexical / MiniLM | .9646 / .9577 | .9646 / .9577 |

On the expanded set the lexical display distribution was unchanged at 0 minimum, 35.1 median, 66.1 p95 and 75.6 maximum. The [calibration analysis](qualification-calibration.md) explains why the historical capped transform increased Spearman through ties. Raw lexical qualification reversals concern mandatory FastAPI, related platform experience, healthcare keyword repetition and unsupported seniority. Evidence-first ordering corrected those comparisons.

| Final ordering signal | Expanded topical | Expanded qualification | Held-out topical | Held-out qualification |
| --- | ---: | ---: | ---: | ---: |
| Lexical | 20/20 | 14/18 | 9/14 | 12/14 |
| MiniLM | 20/20 | 14/18 | 14/14 | 14/14 |
| Fixed equal fusion | 20/20 | 15/18 | 12/14 | 14/14 |
| Mandatory-first qualification, each relevance signal | — | 18/18 | — | 14/14 |

The held-out classifier still treats “The vendor used Airflow” as candidate use. It also counts duplicate structured and prose skill labels toward material sufficiency, which gives the sparse Kafka case a different uncertainty status. The skill taxonomy misses three targeted Airflow or Kafka mentions and one development Machine Learning mention. The `Technical Experience` heading remains unresolved. These held-out findings should inform later regression fixtures and a fresh holdout.

## Runtime and document robustness

The matched expanded run used Python 3.11.9, CPU PyTorch and offline Hugging Face mode. Cold dense startup plus first request was 19.27 s baseline and 14.90 s final. Warm cached median and p95 were 20.36 / 34.11 ms baseline and 16.79 / 26.81 ms final. These are local measurements. The model revision is the same. The safetensors file was 86.7 MiB and the expanded workload retained 22 job vectors using about 44.3 KiB estimated cache storage. A separate Windows process measurement peaked at 495.7 MiB baseline and 493.8 MiB final after one dense request. The service loads the dense model lazily, and the lexical path requires no model initialization.

Six alternating model-free lexical runs used 1,640 samples per run and 9,840 per version. The median of run medians was .154 ms baseline and .168 ms final. The median of run p95s was .365 ms baseline and .463 ms final. Baseline p95s ranged from .295 to .460 ms and final p95s from .299 to .772 ms. The expanded model benchmark separately measured .218/1.457 ms baseline and .208/1.354 ms final. These measurements show a small model-free tail increase with substantial run variation.

Generated one- and two-column PDFs preserved searchable text. Side-by-side reading order remains a limitation. Interleaved DOCX tables now stay with their headings. Inline and repeated headings, nonbreaking whitespace, long valid PDFs, and unreadable files had regression coverage. Blank and scanned PDFs provide actionable warnings, including using searchable text or applying OCR separately. The service requires a text layer for extraction. Empty, zero and non-finite embedding outputs trigger deterministic fallback before job-cache insertion. The benchmark also verified model-load and encoding failures, disabled-fallback exceptions, and cached score/evidence equality.

## Backend integration and verification

The exported integration checkpoint `c7fb101` and latest published IDE tip `38dc073` yielded the same direct-evidence agreement, 42/46 on the AI4 extension and 64/72 on the new cases. The AI4 agreement was previously 43/46 against integration. It moved from 38/46 to 37/46 against the backend present on the feature branch. Correcting the shared AP false positive in AI Services exposed the backend discrepancy. The published IDE tip includes the taxonomy security remediation and still credits AP Physics and the three healthcare keyword-list requirements directly.

For the backend owner, keep acronym context local to an evidence clause and reject academic AP expansions before assigning Accounts Payable. Gate evidence by candidate activity or explicit structured declaration before assigning direct status. Retain declared-only provenance separately from demonstrated work, preserve transfer as a distinct category, and apply the existing coverage tiers before the existing weighted score. Replay the same fixtures after B5 lands. The [ATS matrix](ats-recommendation-review.md) provides separate backend recommendation patches and test cases.

Full AI Services pytest passed 177 tests. The selected backend matching, freshness, ATS and evidence suites passed 78 tests. The integration and IDE exports each passed five focused tests. These runs reported zero skips. PostgreSQL migration tests were outside the selected backend run. Ruff and Git whitespace checks passed. Hosted CI and CodeQL closure remain to be verified.

## Reproduction

From the AI Services environment, use `python benchmarks/run_challenge.py` for the original fixture, `--expanded` for the 41-profile suite, and `--split development` or `--split held_out` for the new suite. Set `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `OMP_NUM_THREADS=2` and `MKL_NUM_THREADS=2` for the measured CPU setup. Use `--expanded --lexical-only --repeats 40` for timing without the model. The 30-pair comparison is `python evaluate_similarity_models.py`. The 120-pair pilot runner lives under `evaluation/scripts`; its hard-coded checkout root was pointed at each exported tree for this comparison. Run the cross-runtime benchmark in the backend test environment with both the selected backend tree and AI Services source and fixtures present.

## Changed paths

- AI Services runtime includes `src/api/app.py`, `src/extractors/skill_extractor.py`, `src/normalizers/acronym_context.py`, `src/parsers/docx_parser.py`, `src/parsers/pdf_parser.py`, `src/parsers/section_detector.py`, `src/similarity/embedding_matcher.py`, and `src/similarity/evidence.py`.
- AI Services evaluation includes `benchmarks/run_challenge.py`, `evaluate_similarity_models.py`, `fixtures/evaluation/independent_resume_challenge.json`, and the benchmark notes linked here.
- AI Services tests include `tests/test_document_robustness.py`, `tests/test_evidence_parity.py`, `tests/test_independent_challenge.py`, `tests/test_project_entities.py`, and `tests/test_skills.py`.
- Backend changes are the benchmark tests `backend/tests/test_cross_runtime_evidence_benchmark.py` and `backend/tests/test_ats_recommendation_intelligence_benchmark.py`.
