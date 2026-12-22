# C4 r04 — Redacted Actual-Model Run Evidence

**Run:** C4 Track B r04  
**Evidence type:** Actual-model API-level assessment; structured result and tool/usage audit  
**Model configuration:** `gpt-6-luna`, reasoning `medium`  
**Input class:** Existing synthetic `phase2_08` fixture and bachelor-profile fixture  
**Privacy review:** User-identifying values, profile contents, session identifiers, assessment UUID, provider request IDs, credentials, and transport secrets are omitted. Profile references below name only data categories, not their values.

## Execution trace

1. **Manager started the assessment** for the fixture event and called `read_official_jd`. The tool returned the fixture JD document; its source metadata had no URL, origin, publisher title, retrieval time, or revision.
2. **Manager delegated Verification.** Verification made two completed model calls. It extracted the API-development role, a bachelor's-or-higher condition, and a scheduled deadline from the fixture text. It marked verification `uncertain` because the document/tool result did not establish the posting publisher or official origin. The extracted facts therefore were not treated as verified against an official posting source.
3. **Manager delegated Personal.** Personal made one completed model call and returned an assessment for the role. It referenced profile categories `education`, `experience`, `skills`, `preferred_roles`, `preferred_work_conditions`, and `preferred_employment_types`. Qualification was `unknown`; capability fit and preference fit were `partial`. The record contains no need to disclose the underlying profile values to show this use of profile evidence.
4. **Manager returned the final proposal.** The final action was `hold`, reason code `UNVERIFIED_FACTS`, with the explanation: “공식 근거 또는 모집 상태 확인이 필요합니다.” Approval was not required or proposed.

## Recorded outcome and limits

- Tool order: `read_official_jd` → `task:verification` → `task:personal`.
- All three tool calls were recorded successful. Manager used three Responses API calls; Verification used two; Personal used one. Total: six completed model calls.
- Usage: 10,470 input tokens and 1,599 output tokens (12,069 total); approximately 16.2 seconds; estimated cost USD $0.00165758; Tavily calls: 0.
- Source status remained `fixture`. No provenance was injected or promoted. No approval or Calendar record was created.
- This was an API-level run, not a browser/UI approval demonstration. Duplicate-event silence after a recommendation was not tested.
- The retained report contains the structured assessment and stage-tagged usage/tool evidence, not the raw provider response bodies. This artifact is a redacted summary of that record, not a byte-for-byte model transcript or a deterministic response replay.

## Evidence location and provenance

Source artifacts are preserved under `services/agent/.agent-state/session-c4-api-e2e-20261222-r04/` (`report.json`, `input-manifest.json`, `track-b-events.jsonl`, `track-b.sqlite3`, and the API driver). The original r04 report records hashes for the fixture inputs and code used. The full source artifacts remain available for authorized review; use this redacted summary for submission-facing sharing.

This evidence is prepared for Session I and the demo owner. No additional model call or product-code change was made to prepare it.
