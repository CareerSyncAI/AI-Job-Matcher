# CareerSync AI service

This internal FastAPI service provides PDF/DOCX text and section parsing, skill normalization, entity extraction and semantic comparison. Follow the [repository setup](../README.md#3-ai-service) for Python dependencies, the shared `AI_SERVICE_API_KEY` and startup on port 8001.

| Method and path | Purpose |
| --- | --- |
| `GET /health` | Service and matcher capabilities |
| `POST /api/v1/ai/parse-resume` | PDF/DOCX text and sections |
| `POST /api/v1/ai/extract-entities` | Skills, experience and education |
| `POST /api/v1/ai/normalize-skills` | Canonical skill labels |
| `POST /api/v1/ai/semantic-match` | Candidate profile and job similarity, with evidence and diagnostics |

POST requests use `X-AI-Service-Key` by default. See the [API contract](../docs/ai-service-contract.md) for request and response fields. `raw_similarity` is bounded to 0–1. The unclamped cosine is in diagnostics, and the 0–100 similarity index is for display.

At AI31, entity extraction returns the highest reported completed degree first and records credential status in `extraction_metadata.qualifications`. Semantic matching reports evidence for supported AND/OR components and requires direct, dated use in the same line for skill-tenure claims. Ambiguous requirements, unfamiliar credentials and invalid expiry dates retain uncertainty.

<a id="3-offline-model-readiness"></a>

## Matcher and offline behavior

The default `baseline` matcher uses deterministic sublinear TF-cosine. A request with `method: "embedding"` chooses the optional CPU diagnostic, which uses 384-dimensional `sentence-transformers/all-MiniLM-L6-v2` at revision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`. It uses bounded tokenizer windows and cache-only lazy initialization. If the model or inference fails, the default fallback returns deterministic similarity and evidence with status and method `fallback`. The backend owns recruiter ranking.

To demonstrate dense inference, use a cache that already contains the pinned snapshot. In the AI-service terminal, optionally set `EMBEDDING_CACHE_DIR` to the model cache and leave `EMBEDDING_DEVICE` on `cpu`. Set `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` in that shell, then run `python smoke_test_embedding.py`. An `ok` result with `sentence_embedding` verifies inference. Restart the service after preparing a previously missing cache to clear its recorded initialization failure. The standard submission demo uses the baseline.

The default test suite uses deterministic encoder doubles for dense unit and API behavior. The cached-model smoke command above verifies real MiniLM inference separately.

## Recorded evaluation

See the [AI20 checkpoint](benchmarks/final-intelligence-checkpoint.md) and [AI25 checkpoint](benchmarks/ai21-ai25-checkpoint.md) for recorded synthetic evaluation, timing conditions and limitations. Relevance scores and evidence annotations describe the evaluated fixtures. Real hiring outcomes, unseen domains and end-to-end latency require separate validation. Image-only PDFs require a searchable text layer or external OCR.
