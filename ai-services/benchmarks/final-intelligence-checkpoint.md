# CareerSyncAI intelligence checkpoint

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
