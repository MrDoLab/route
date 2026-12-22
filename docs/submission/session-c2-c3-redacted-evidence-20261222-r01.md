# C2 / C3 Independent Actual-Model Evidence — Redacted

**Prepared for:** Session I submission package  
**Model:** `gpt-6-luna`, medium reasoning, as recorded by the owning runs  
**New calls in this summary:** 0

This is a redacted index of two independent evaluation tracks. It contains no profile values, posting names/URLs, provider request IDs, credentials, or private SQLite paths. Original run files are preserved locally and are excluded from submission.

## C2 — independent Verification

- **Run:** `session-c2-independent-verification-20261222-r02`.
- **Scope:** Verification-only actual-model assessment on three real-JD inputs. No Manager decision, Personal result, search, recommendation, approval, or product workflow is claimed from this track.
- **Recorded result:** 29 of 29 extracted quote references matched the corresponding original text. This is quote-grounding evidence for the evaluated inputs; it does not establish official publisher provenance or end-to-end recommendation quality.
- **Evidence references:** `docs/submission/session-c4-final-validation-20261222-r01.md` records the C2 result; `services/agent/evaluation/c2_verification_only.py` is the independent Verification harness. C2 source/code snapshot differs from the later C1-era checkout, so this is a run-specific result, not a regression result for the final integrated tree.

## C3 — independent Personal assessment

- **Run:** `c3-personal-real-model-20261222-r01`.
- **Scope:** Personal-only actual-model calls over six comparison rows, using manually constructed Verification results. This was not a full Manager/Verification/search workflow and did not establish source provenance.
- **Recorded usage:** 8 calls total; 17,236 input tokens, 6,947 output tokens (including 2,752 reasoning tokens), 3,897 cached input tokens; estimated OpenAI cost USD 0.00515464; Tavily calls 0.
- The report notes that one response from an interrupted attempt was not retained as a completed case but its measured usage is included in aggregate totals. The approved call/token/spend ceilings were not exceeded. No claim is made that all six rows came from one uninterrupted attempt.
- **Evidence references:** the original C3 evaluation and private inputs are retained under `services/agent/evaluation/` but excluded from the submission manifest because the plan identifies reuse of an actual saved user profile. This summary preserves only aggregate scope and usage.

## Interpretation boundary

C2 supports a limited claim about exact-text quote matching in three Verification results. C3 supports a limited claim about six independent Personal comparisons and recorded usage. Neither alone establishes a verified opportunity, Manager decision, recommendation, or calendar action. They are actual-model evaluations and must remain separate from the offline scripted Agent demo and fixture E2E.
