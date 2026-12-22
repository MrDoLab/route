"""Run the approved C3 Personal-only real-model profile comparison."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from langchain.agents import create_agent
from langchain_core.messages import HumanMessage

import app.paid_access as paid_transport
from app.agents.model import make_chat_model, missing_model_settings, model_tracing
from app.agents.policy import personalization_issue
from app.agents.workflow import PERSONAL_PROMPT, Workflow
from app.config import PAID_TEST_EFFORT, PAID_TEST_MODEL, SERVICE_ROOT, Settings
from app.paid_access import PaidAccess, PaidAccessError, active_paid_access
from app.schemas.assessment import PersonalizationResult, VerificationResult
from app.schemas.job import UserProfile

RUN_ID = "c3-personal-real-model-20261222-r01"
INPUT_PATH = SERVICE_ROOT / "evaluation" / "c3-personal-real-model-inputs-20261222-r01.json"
PROFILE_ARTIFACT = (
    SERVICE_ROOT
    / ".agent-state"
    / "collector-session-a92645c55b764d07b342717bdf2dc146"
    / "saved-profile.json"
)
PROFILE_DATABASE = PROFILE_ARTIFACT.parent / "runs.sqlite3"
BASE_RUN_DIRECTORY = (
    SERVICE_ROOT / ".agent-state" / "paid-tests" / "runs" / RUN_ID / "personal-only"
)
PRIOR_REPORT_PATH = BASE_RUN_DIRECTORY / "report.json"
RUN_DIRECTORY = BASE_RUN_DIRECTORY / "continuation-r03"
MAX_CALLS = 24
TOKEN_CEILING = 100_000
OUTPUT_CAP = 2_048
SPEND_CEILING_USD = 0.10
INPUT_RATE_UPPER_USD_PER_M = 0.125
OUTPUT_RATE_USD_PER_M = 0.50


@dataclass
class C3Access(PaidAccess):
    starting_calls: int = 0
    reserved_input_bytes: int = 0

    def begin(self, provider: str) -> int:
        if provider == "openai" and self.starting_calls + self.model_calls >= MAX_CALLS:
            raise PaidAccessError("c3_model_call_cap")
        return super().begin(provider)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def cost_upper_bound(input_tokens: int, output_tokens: int) -> float:
    return (
        input_tokens * INPUT_RATE_UPPER_USD_PER_M + output_tokens * OUTPUT_RATE_USD_PER_M
    ) / 1_000_000


def load_inputs():
    data = read_json(INPUT_PATH)
    if data["run_id"] != RUN_ID:
        raise ValueError("run_id_mismatch")
    actual_artifact = UserProfile.model_validate(read_json(PROFILE_ARTIFACT))
    with sqlite3.connect(PROFILE_DATABASE.resolve().as_uri() + "?mode=ro", uri=True) as db:
        row = db.execute(
            "SELECT payload FROM workspace_profiles ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
    if row is None:
        raise ValueError("actual_profile_missing")
    actual_db = UserProfile.model_validate_json(row[0])
    if actual_artifact.model_dump() != actual_db.model_dump():
        raise ValueError("actual_profile_artifact_database_mismatch")

    profiles = {
        "A_actual_saved_profile": actual_artifact,
        "B_master_ai_research_fixture": UserProfile.model_validate(
            data["profiles"]["B_master_ai_research_fixture"]["profile"]
        ),
        "C_synthetic_condition_complete": UserProfile.model_validate(
            data["profiles"]["C_synthetic_condition_complete"]["profile"]
        ),
    }
    verifications = {
        key: VerificationResult.model_validate(value)
        for key, value in data["verification_results"].items()
    }
    return data, profiles, verifications, actual_artifact


def preflight_budget(profiles, verifications) -> dict:
    # UTF-8 request bytes form an intentionally conservative input-token upper
    # bound. The live HTTP hook below enforces the same reservation per request.
    request_input_estimate = max(
        len(
            (
                PERSONAL_PROMPT
                + "\n"
                + verification.model_dump_json()
                + "\nUSER_PROFILE\n"
                + profile.model_dump_json(exclude={"user_id"})
            ).encode("utf-8")
        )
        for verification in verifications.values()
        for profile in profiles.values()
    )
    schema_and_framing_estimate = len(
        json.dumps(PersonalizationResult.model_json_schema(), ensure_ascii=False).encode("utf-8")
    ) + 4_096
    request_input_estimate += schema_and_framing_estimate
    initial_case_count = 6
    worst_case_input = request_input_estimate * initial_case_count
    worst_case_output = initial_case_count * OUTPUT_CAP
    worst_case_total = worst_case_input + worst_case_output
    upper_cost = cost_upper_bound(worst_case_input, worst_case_output)
    if worst_case_total > TOKEN_CEILING:
        raise PaidAccessError("preflight_token_ceiling_exceeded")
    if upper_cost > SPEND_CEILING_USD:
        raise PaidAccessError("preflight_spend_ceiling_exceeded")
    return {
        "initial_calls": initial_case_count,
        "max_estimated_input_tokens": worst_case_input,
        "max_output_tokens": worst_case_output,
        "max_total_tokens": worst_case_total,
        "upper_bound_cost_usd": round(upper_cost, 8),
    }


def profile_digest(profile: UserProfile) -> str:
    return hashlib.sha256(profile.model_dump_json(exclude={"user_id"}).encode()).hexdigest()


async def run_case(model, profile, verification, profile_label: str, job_label: str):
    diagnostics: list[dict] = []

    # The existing Workflow method supplies the same structured-output recovery
    # behavior without constructing or executing Verification/Manager nodes.
    response_policy = Workflow(
        lookup=type("Lookup", (), {"retries": []})(),
        profile=profile,
        previous=None,
        verification=verification,
        diagnostic_sink=diagnostics.append,
    )
    personal_agent = create_agent(
        model,
        system_prompt=PERSONAL_PROMPT,
        response_format=response_policy.response_format(PersonalizationResult, "personal"),
        name="route-personal",
    )
    messages = [
        HumanMessage(
            content="VERIFICATION\n"
            + verification.model_dump_json()
            + "\nUSER_PROFILE\n"
            + profile.model_dump_json(exclude={"user_id"})
        )
    ]
    calls_before = active_paid_access.get().model_calls
    output = None
    issue = None
    for attempt in range(2):
        result = await personal_agent.ainvoke(
            {"messages": messages},
            config={"recursion_limit": 10, "metadata": {"route_agent_stage": "personal"}},
        )
        candidate = result.get("structured_response")
        if not isinstance(candidate, PersonalizationResult):
            break
        issue = personalization_issue(candidate, verification, profile)
        if issue is None:
            output = candidate
            break
        diagnostics.append({"kind": "personalization_validation", "issue": issue})
        if attempt == 0:
            messages.append(
                HumanMessage(
                    content=issue
                    + " Review every role. If a profile field is missing or does not support "
                    "a judgment, use unknown with an empty reference list."
                )
            )
    return {
        "job": job_label,
        "profile": profile_label,
        "status": "completed" if output else "failed",
        "model_calls": active_paid_access.get().model_calls - calls_before,
        "structured_output": output.model_dump(mode="json") if output else None,
        "policy_valid": output is not None,
        "last_policy_issue": issue,
        "diagnostics": diagnostics,
    }


async def execute() -> dict:
    data, profiles, verifications, actual_profile = load_inputs()
    budget = preflight_budget(profiles, verifications)
    prior = read_json(PRIOR_REPORT_PATH)
    prior_cases = prior.get("cases", [])
    prior_keys = {(case["job"], case["profile"]) for case in prior_cases}
    prior_calls = prior.get("model_calls", 0)
    prior_total = prior.get("total_tokens", 0)
    prior_input = prior.get("usage", {}).get("input_tokens", 0)
    prior_output = prior.get("usage", {}).get("output_tokens", 0)
    prior_cost = prior.get("estimated_cost_usd") or 0.0
    settings = Settings(
        openai_model=PAID_TEST_MODEL,
        openai_reasoning_effort=PAID_TEST_EFFORT,
        openai_max_output_tokens=OUTPUT_CAP,
        langsmith_tracing=False,
        search_max_model_calls=24,
        search_max_tokens=TOKEN_CEILING,
    )
    missing = missing_model_settings(settings)
    if missing:
        raise PaidAccessError("missing_settings:" + ",".join(missing))
    if RUN_DIRECTORY.exists():
        raise PaidAccessError("run_directory_already_exists")
    RUN_DIRECTORY.mkdir(parents=True)
    audit_path = RUN_DIRECTORY / "audit.jsonl"

    def write_audit(event: dict):
        with audit_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(event, ensure_ascii=False) + "\n")

    access = C3Access(stage="web-expanded", write=write_audit, starting_calls=prior_calls)
    token = active_paid_access.set(access)
    started = perf_counter()
    cases = []
    try:
        with model_tracing(settings):
            original_before = paid_transport.before_openai

            def reserve_token_budget(request):
                request_bytes = len(request.content or b"")
                used_input = sum(row["input_tokens"] or 0 for row in access.openai_usage)
                used_output = sum(row["output_tokens"] or 0 for row in access.openai_usage)
                prospective_input = prior_input + used_input + request_bytes
                prospective_output = prior_output + used_output + OUTPUT_CAP
                if prospective_input + prospective_output > TOKEN_CEILING:
                    raise PaidAccessError("token_ceiling_pre_request_guard")
                original_before(request)
                access.reserved_input_bytes = prospective_input

            paid_transport.before_openai = reserve_token_budget
            model = make_chat_model(settings)
            for job_label, verification in verifications.items():
                for profile_label, profile in profiles.items():
                    if (job_label, profile_label) in prior_keys:
                        continue
                    cases.append(await run_case(model, profile, verification, profile_label, job_label))
                    used_tokens = sum(
                        (row["input_tokens"] or 0) + (row["output_tokens"] or 0)
                        for row in access.openai_usage
                    )
                    if prior_total + used_tokens > TOKEN_CEILING:
                        access.fail("token_ceiling_exceeded")
                        raise PaidAccessError("token_ceiling_exceeded")
                    estimate = access.estimated_cost()
                    if estimate is not None and prior_cost + estimate > SPEND_CEILING_USD:
                        access.fail("spend_ceiling_exceeded")
                        raise PaidAccessError("spend_ceiling_exceeded")
                    if access.failed:
                        raise PaidAccessError(access.failed)
            paid_transport.before_openai = original_before
    except Exception as exc:
        access.fail(str(exc) if isinstance(exc, PaidAccessError) else type(exc).__name__.lower())
    finally:
        if "original_before" in locals():
            paid_transport.before_openai = original_before
        active_paid_access.reset(token)

    attempt_usage = {
        "input_tokens": sum(row["input_tokens"] or 0 for row in access.openai_usage),
        "output_tokens": sum(row["output_tokens"] or 0 for row in access.openai_usage),
        "reasoning_tokens": sum(row["reasoning_tokens"] or 0 for row in access.openai_usage),
        "cached_input_tokens": sum(row["cached_input_tokens"] or 0 for row in access.openai_usage),
    }
    usage = {
        key: prior.get("usage", {}).get(key, 0) + value
        for key, value in attempt_usage.items()
    }
    total_tokens = usage["input_tokens"] + usage["output_tokens"]
    aggregate_cases = prior_cases + cases
    all_case_keys = {(case["job"], case["profile"]) for case in aggregate_cases}
    report = {
        "run_id": RUN_ID,
        "execution_kind": "real_model_personal_only_manual_verification_inputs",
        "created_at": datetime.now(UTC).isoformat(),
        "status": "completed" if len(all_case_keys) == 6 and all(c["status"] == "completed" for c in aggregate_cases) else "partial_or_failed",
        "failure": access.failed,
        "model": PAID_TEST_MODEL,
        "reasoning_effort": PAID_TEST_EFFORT,
        "model_calls": prior_calls + access.model_calls,
        "attempt_model_calls": access.model_calls,
        "search_api_calls": access.search_calls,
        "verification_agent_calls": 0,
        "manager_calls": 0,
        "elapsed_ms": round((perf_counter() - started) * 1000, 2),
        "usage": usage,
        "total_tokens": total_tokens,
        "estimated_cost_usd": round(prior_cost + (access.estimated_cost() or 0.0), 8),
        "approved_ceilings": {"model_calls": MAX_CALLS, "tokens": TOKEN_CEILING, "estimated_spend_usd": SPEND_CEILING_USD},
        "preflight_worst_case": budget,
        "actual_profile_sha256": profile_digest(actual_profile),
        "cases": aggregate_cases,
        "attempt": "continuation-r03",
        "prior_attempt_report": str(PRIOR_REPORT_PATH.relative_to(SERVICE_ROOT)),
        "interpretation_limit": "Personal-only outputs from manually structured VerificationResult inputs; not Verification Agent output, source verification, Manager decisions, or end-to-end recommendations.",
    }
    (RUN_DIRECTORY / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (BASE_RUN_DIRECTORY / "final-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approve-run-id", required=True)
    args = parser.parse_args()
    if args.approve_run_id != RUN_ID:
        parser.error("--approve-run-id must match the user-approved run ID")
    report = asyncio.run(execute())
    print(json.dumps({key: report[key] for key in ("run_id", "status", "failure", "model_calls", "usage", "estimated_cost_usd")}, ensure_ascii=False, indent=2))
    print(f"Report: {RUN_DIRECTORY / 'report.json'}")
    return 0 if report["status"] == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
