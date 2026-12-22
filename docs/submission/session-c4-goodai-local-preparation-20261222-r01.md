# Session C4 - GoodAI Local Preparation

**Run ID:** `session-c4-goodai-local-preparation-20261222-r01`  
**Date:** 2026-12-22 (Asia/Seoul)  
**Execution kind:** saved-material and local product-API input preparation only  
**External model/Tavily calls in this run:** 0  
**Estimated cost in this run:** USD 0

## Purpose and boundary

Prepare the GoodAI saved-posting input, saved user profile, provenance path, isolation settings, and approved model budget for C4. C1 has not reported its policy changes and regression checks complete. No external model request was made. The existing `public_job_evaluation.py` was not treated as the final C1 handoff or run as C4 because it fabricates `confirmed` provenance in code and its current entry point evaluates multiple cases.

## Saved GoodAI posting

Session B's saved posting is available at `services/agent/.agent-state/collector-evidence/20261222T061147Z-session-c-5bb768/`.

| Field | Saved value |
| --- | --- |
| Job ID | `local_9277b1f4902a4ba6981e6c7251ac962c` |
| Revision | `v_45eedd1ae99d415eddff8ce6` |
| Document ID in exported posting manifest | `d_0d3e0930e73cd51ff3710ff9b25533e9111b` |
| Posting URL | `https://goodaiglobal.ninehire.site/job_posting/QHucpfDq` |
| Captured | `2026-12-22T06:11:47.808Z` |
| Saved body | 1,272 characters; SHA-256 UTF-8 `84cbabcf803d7b38404cff71ce493adb3729a93b939115883d3a44bad99855d2` |
| Capture | HTML returned `no_text`; Tavily Extract then accepted the body; origin `public_excerpt` |
| Session B source label | `unverified_for_session_c_recheck` |

The body, revision, and timestamp are preserved in `session-c-documents.jsonl`, `session-c-postings.json`, and `manifest.json`. These originals were read only.

## Publisher evidence found

Session B supplied `https://www.goodai-global.com/ko/hr/recruit` as an independent publisher-proof URL for recheck. The saved posting capture also contains self-declared site metadata naming GoodAI Global.

A separate historical live search run, `c54cdabb-ab91-4fb6-ad8e-fd9f01500bed`, observed a link from `https://goodaiglobal.ninehire.site/recruit` to the exact `QHucpfDq` posting with a matching posting title. It is useful platform-level link evidence. The saved run ended `no_verified_opportunities`, has no source provenance for this candidate, and records five Tavily credits and one model response from that earlier run. Those calls are historical and are not C4 usage. The parent page is a NineHire page and does not independently establish that the employer's official site authorizes the publisher relationship.

The saved Session B `source-proofs.json` and `independent-source-inputs.json` list the employer recruitment URL, but do not contain a captured link edge from `goodai-global.com` to the NineHire recruiting page or posting. Session B's handoff explicitly says these are leads for recheck, not confirmation.

Current `SEARCH_OFFICIAL_DOMAINS` is empty. In `SearchSession._assess_source()` (`services/agent/app/search.py`), an observed employer-to-posting link can become confirmed only when its publisher is independently trusted by the configured official-domain roots and the company, role, and posting identity checks pass. A self-identifying NineHire page is not a trust root. The saved material therefore does not currently support `source_status=confirmed` through the regular provenance path.

## Normal product ingestion and provenance path

- The Agent Demo UI posts normal candidate input to `POST /demo/postings` through the same-origin Next proxy.
- `demo_routes.import_postings()` rejects client-provided `source_provenance` with `SOURCE_PROVENANCE_SERVER_MANAGED` (`services/agent/app/demo.py`). The client cannot set the status.
- A posting imported without provenance is treated as unverified by `AgentManager`; the final source gate holds it. Directly inserting a confirmed row or constructing provenance in a test runner is outside this C4 path.
- For live candidates, `SearchSession`/`BroadSearch` captures pages and observed links, then `_assess_source()` checks trusted origin or a trusted publisher link chain. The current trusted-root configuration is empty.

An isolated Live Agent/Next instance was briefly started on Agent port `8124` and Frontend port `3124`, with LangSmith tracing disabled and SQLite path `services/agent/.agent-state/session-c4-goodai-20261222-r01.sqlite3`. Through the same-origin Next API, the saved profile POST returned `changed=true, queued=0`. A normal JSON import then saved the GoodAI body with `autoAssess=false`, no `source_provenance` field, and no model request. The stored text matched the saved Session B body exactly. The import path labels the document `json_jd`, reflecting transport through the JSON import action; it does not establish source trust. Stored provenance is null. The isolated database contains two profile rows from two local setup sessions and one posting row. Both servers were stopped; the isolated DB remains for preparation evidence.

The first POST included Session B's local job ID and received HTTP 404 because that ID was not registered in the new demo session. Retrying through normal import without a supplied ID generated the local job ID `local_ae9c981a19134e6aa5e953a74d448554`, revision `v_34004933e442bf3d18fe0d2a`, and succeeded. The setup session cookie was not retained, so a later C1-compliant browser run should re-enter the profile and posting in one fresh browser session before assessment and action.

Without a normal server route that has trusted publisher evidence, the C4 saved-posting path must remain unverified and cannot proceed to recommend, approval, or product import. Do not run the paid assessment expecting a confirmed source until C1's handoff identifies a valid existing path or the trust-root evidence is legitimately available through normal configuration.

## Saved user profile

The saved workspace profile artifact and latest `workspace_profiles` row in the matching read-only Session A database were validated against the same `ProfileInput` schema and matched exactly. Eleven non-empty profile fields are present. The profile fingerprint for integrity comparison is `c7689db50e834faf88ffb4676b0863efa4b7ff002dd6ca99b4c24fa30f284644`.

The original profile contains private user data and is not copied into this report. The eventual isolated execution should save it through the normal `/demo/profile` UI flow; no source profile database row was changed.

## C1 handoff and current runner status

As of this preparation, C1 has not reported its workflow/policy changes or regression checks complete. No final C1 run ID, runner path, changed-file list, or approved execution command has been handed off.

- `services/agent/evaluation/c2_verification_only.py` is a Verification-only harness. It explicitly has no Manager or Personal calls and no approval/import path.
- The current `services/agent/app/public_job_evaluation.py`/`paid_test.py` path evaluates a multi-case set and has no GoodAI-only selector or 24,000-token command cap in the current checkout. `public_job_evaluation.py` constructs confirmed provenance directly, so it is not suitable for product-path source validation.
- These files were not run or changed. Recheck the final C1 handoff before selecting a runner.

## C4 execution envelope prepared

The user's approval is limited to one GoodAI saved-material assessment, maximum 8 model calls, aggregate 24,000 tokens, and estimated USD 0.02. Tavily/search calls are 0. Stop before an API request if the final runner cannot enforce every cap. The approval does not extend to extra source-search or Extract calls.

For a future isolated browser session after C1 is complete, the Session G launch shape is:

```powershell
& .\scripts\activate-dev.ps1
$previousStatePath = $env:AGENT_STATE_PATH
$previousTracing = $env:LANGSMITH_TRACING
$env:AGENT_STATE_PATH = Join-Path (Get-Location) 'services/agent/.agent-state/session-c4-goodai-20261222-r01.sqlite3'
$env:LANGSMITH_TRACING = 'false'
try {
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-agent-demo.ps1 -Live -AgentPort 8124 -FrontendPort 3124
}
finally {
    $env:AGENT_STATE_PATH = $previousStatePath
    $env:LANGSMITH_TRACING = $previousTracing
}
```

This only prepares an isolated live Agent and same-origin browser session; it does not solve the missing source trust evidence or apply a token cap to an unverified runner. Use the final C1 GoodAI-only runner's exact command after handoff. The profile and posting must enter by normal UI/API routes. If source provenance remains unconfirmed, stop before model assessment, approval, and import, and record that limitation.

## Checks performed

- Read Session B's saved manifest, posting export, original JD text, source-proof references, and integration handoff.
- Confirmed the GoodAI original's job/revision/body digest without changing it.
- Confirmed the saved profile matches its read-only database row; private values were not copied here.
- Inspected the existing saved live-search candidate and current provenance code/configuration.
- Saved the profile and posting through normal same-origin product API paths to the isolated database. No source provenance was injected; auto-assessment was off.
- Started and stopped the local Agent/Frontend only. No new web/search requests, tests, or external model calls were made.
- Next dev added `.next-agent-3124/types/**/*.ts` and `.next-agent-3124/dev/types/**/*.ts` to `apps/frontend/tsconfig.json`; these generated type includes are retained for this isolated distDir.
