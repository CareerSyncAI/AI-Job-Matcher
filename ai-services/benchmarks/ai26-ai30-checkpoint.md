# AI26–AI30 intelligence checkpoint

Development started at AI25 commit `3ec029f1bd39a22266a1cdbb852f7932f92959d6`. The new controls are synthetic development regressions. The prior benchmark datasets and historical results remain available at the AI25 checkpoint. [AI21–AI25 checkpoint](ai21-ai25-checkpoint.md)

| Phase | Defect addressed and behavior |
| --- | --- |
| AI26 | Invalid month numbers, future dates and date-only lines could contribute to tenure. The extractor now requires a dated role record, preserves year-only precision, reports a conservative month span and counts overlapping contract, freelance and employee roles once. Internships stay visible outside the professional total. Career-break and project dates provide context without adding tenure. A summary seniority claim supplies no tenure. |
| AI27 | Degree lines could report the first year of a range as graduation, infer a degree from an institution name, or represent study in progress as a completed award. The extractor distinguishes reported awards from in-progress or incomplete study, recognizes common degree abbreviations and selected equivalent specialization names, and keeps the terminal year when the dates support it. The existing extraction metadata now carries verbatim qualification evidence. The certification section distinguishes reported, pending, expired and currently valid claims, records an explicitly named issuer, and identifies training or exam preparation. |
| AI28 | Compound labels and duration-qualified skills were previously literal strings. Explicit single-operator AND and OR groups now include evidence per component. Supported minimum-duration forms count only source-dated candidate use in the experience section, merging overlaps and retaining the source quotes. Degree level, specialization and certification validity are evaluated from their respective sections. Named AWS services and selected .NET tools and languages have their own evidence aliases. Unclear equivalencies and mixed AND/OR expressions prompt clarification. |
| AI29 | The new requirement-context benchmark compares the same MiniLM query with a candidate work line and with that line plus unrelated resume context. The experiment runs in the benchmark only. |
| AI30 | Match feedback consolidates repeated aliases with mandatory entries first, cites the actual candidate declaration, and uses requirement-specific notes for missing dates, pending degrees, credential validity and unresolved group members. The evidence status describes what the supplied profile supports. This AI-service path uses the existing match breakdown and entity extraction metadata. |

## Shadow experiment

The six development pairs include direct versus adjacent experience or adjacent versus unrelated activity. Pinned CPU MiniLM ordered **6/6** with whole-profile text and **6/6** with work lines. Selecting work lines increased the score margin in four comparisons. Deterministic evidence supported all three direct examples and withheld direct credit from the three adjacent-only examples favored by MiniLM. These controls show how topical relevance can help retrieve context while the evidence rules retain responsibility for qualification credit.

Run `python -m benchmarks.shadow_requirement_context` from `ai-services` with the pinned MiniLM snapshot already available and `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `OMP_NUM_THREADS=2` and `MKL_NUM_THREADS=2`. The runner encodes 30 unique strings once, reusing each requirement query across both representations.

## Closure verification

The full AI-service suite passed **219 tests** in 24.06 seconds, with five warnings from existing TestClient, HTTP status and duplicate-archive paths. The qualification regression file adds 19 cases, including the two public API entry points. Ruff and staged Git whitespace checks passed.

## Boundaries

- Dates use elapsed calendar months and the published date precision. Year-only bounds use the latest possible start month and the earliest possible end month. Undated roles and narrative year totals need confirmation. Numeric skill minimums currently accept common integer-year forms and explicit dated-use sentences.
- Degree matching compares the named level and specialization where supplied. It requires review for open-ended substitutions, unfamiliar credentials and ambiguous wording. Reported credentials and issuer names come from the resume and still need external verification where required.
- The AI service returns matching evidence and extraction metadata. Resume-wide ATS recommendations are owned by the backend. Historical benchmark reproduction, real-resume validation, hosted CI and cross-runtime checks are deferred.
