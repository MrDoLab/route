# Session C4 Final Validation and Handoff — 2026-12-22

**Run ID:** `session-c4-final-validation-20261222-r01`  
**Scope:** Inspect r04 evidence, check existing response replay support, and review existing fixtures for a policy-valid recommendation candidate. No product or fixture changes and no new model calls were made.

## Phase 1 — r04 actual-model response and replay review

The preserved r04 record is `services/agent/.agent-state/session-c4-api-e2e-20261222-r04/`. Its report, input manifest, stage-tagged `track-b-events.jsonl`, isolated SQLite database, and `track_b_api_e2e.py` are available. The run recorded a completed actual-model API-level assessment for `phase2_08` with `phase2_bachelor`:

- Manager made three Responses API calls: delegated to Verification, delegated to Personal, then returned its final proposal.
- Verification made two calls and returned `uncertain`; Personal made one call and returned profile-specific qualification and fit results.
- Final action was `hold / UNVERIFIED_FACTS`. The recorded successful tool calls were `read_official_jd`, `task:verification`, and `task:personal`.
- Six calls completed, using 12,069 tokens in 16.2 seconds. Estimated cost was USD $0.00165758; Tavily calls: 0. No approval or Calendar job was created.

The existing Demo `REPLAY` mechanism replays event sequences against `AgentManager`; with OpenAI mode it calls the model again. It is not a stored-response replay. `offline_model()` is a scripted/offline model path, not replay of provider responses. `RunHistory` and r04 `report.json` preserve the structured `AssessmentResponse`, stage metadata, tool log, citations, and usage, but r04 did not persist raw provider response bodies or enough provider request/response material to feed those actual model turns back into the model transport. Therefore an API-key-free deterministic replay of the actual six model responses is not available from the preserved artifacts. Do not describe a scripted fixture run as actual-response replay.

For evidence review, open `report.json` and `track-b-events.jsonl` in the r04 artifact directory above. `track_b_api_e2e.py` is the actual API-level driver, but rerunning it starts another assessment and is not a no-cost replay command. The saved SQLite database supports inspection of the original session state. No replay run was performed.

## Phase 2 — existing fixture suitability

Read-only review of `fixtures/jobs/phase2_01.json` through `phase2_10.json`, their documents, and related documents found no candidate suitable for a policy-valid recommendation E2E:

- All ten job records use `https://jobs.example.test/...` source URLs. None contains a source provenance, official publisher, or publisher verification record.
- The available fixture JD documents do not identify an official posting publisher or provide source evidence connecting the document to one. `phase2_09` has no corresponding JD document.
- Some fixtures specify eligibility conditions and a future deadline, but none provides the missing official-source and recruitment-state evidence required to establish a trustworthy live recommendation. `phase2_08` is the demonstrated example: its JD text contains a degree requirement and deadline, while Verification explicitly remained uncertain because origin/publisher details could not be established.
- Several records are purpose-built for distinct evaluation cases, including missing evidence, attachment-dependent eligibility, duplicate events, and profile changes. Their test purpose does not provide publisher provenance.

No fixture was edited, no source status was changed, and no further actual model call was made. The approved Track B ceiling remains 16 attempts / 48,000 tokens / USD $0.05. r03's failed request has unknown usage; the diagnostic request used 1,067 measured tokens; r04 used 12,069. The earlier conservative reservation assigned 10,761 tokens to the unmeasured r03 request, leaving a calculated 24,103 tokens in the cap. Eight call slots remain by attempt count after the one failed r03 request, one diagnostic request, and six r04 calls. The measured cost for the diagnostic plus r04 is USD $0.00184348, in addition to any unknown r03 charge. Budget availability does not make the existing fixtures suitable, so no recommendation/approval/calendar sequence was attempted.

## Session I and demo handoff

The redacted, submission-facing r04 execution evidence is recorded in `session-c4-r04-redacted-evidence-20261222.md` in this directory. It includes Manager delegation, original-JD lookup, Personal profile-reference categories, final hold rationale, and usage totals, with identifying values and provider request IDs omitted.

The submission-ready actual-model example is r04's completed hold. It answers that the real Manager delegated to both subagents and consumed their results; Personal output cited the profile and influenced qualification/fit fields, while unresolved source evidence made final policy behavior hold. There is no approval-before/after comparison or Calendar ID because no approval was proposed. Duplicate silence after a recommendation remains unverified.

Use the r04 report and its artifact directory as the reproducible evidence bundle. Reproducing the same actual model response without API calls is not supported by the saved artifacts. Running the API driver again is a new paid assessment, not replay. Existing scripted tests and `offline_model()` must be labeled scripted/offline and kept distinct from r04's actual-model run.

Known limits: the fixture source is synthetic and unverified; r04 is API-level rather than browser/UI evidence; raw provider response bodies were not retained; no recommend → approval → Calendar → duplicate-silence case was established; and the r03 400 request's usage remains unknown. Existing r01–r04 records remain preserved. No product files, fixtures, trust policy, or evaluation data were modified for this final validation.
