"""Independent real-model replay of ROUTE Verification on saved Session B JD text.

This harness intentionally bypasses Manager and Personal. It reuses the current
Verification prompt, strict Pydantic response schema, model transport guard, and
verification policy checks. Each JD receives exactly one model request.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from langchain.agents import create_agent
from langchain.agents.structured_output import ToolStrategy
from langchain_core.messages import HumanMessage

from app.agents.model import make_chat_model, missing_model_settings, model_tracing
from app.agents.workflow import OUTPUT_RULES, PROVISIONAL_PROMPT
from app.config import PAID_TEST_EFFORT, PAID_TEST_MODEL, Settings
from app.paid_access import PaidAccess, active_paid_access
from app.schemas.assessment import VerificationResult
from app.schemas.job import JobCandidate, UserProfile
from app.search_budget import ModelBudget, active_budget, enforce_search_budget
from app.tools.verification import DocumentLookup
from app.agents.policy import verification_issues

SERVICE_ROOT = Path(__file__).resolve().parents[1]
REPOSITORY_ROOT = SERVICE_ROOT.parents[1]
SOURCE = (
    SERVICE_ROOT
    / ".agent-state"
    / "collector-evidence"
    / "20261222T061147Z-session-c-5bb768"
    / "session-c-documents.jsonl"
)
RUN_ID = os.environ.get(
    "C2_RUN_ID", "session-c2-independent-verification-20261222-r01"
)
OUT = SERVICE_ROOT / ".agent-state" / RUN_ID
ORDER = (
    ("goodai_global", "GoodAI Global"),
    ("daangn", "당근"),
    ("hyundai_autoever", "현대오토에버"),
)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load_inputs() -> list[dict]:
    rows = [json.loads(line) for line in SOURCE.read_text(encoding="utf-8-sig").splitlines()]
    by_url = {row["url"]: row for row in rows}
    urls = (
        "https://goodaiglobal.ninehire.site/job_posting/QHucpfDq",
        "https://careers.daangn.com/jobs/role/8228207003/",
        "https://career.hyundai-autoever.com/ko/o/210269",
    )
    selected = [by_url[url] for url in urls]
    return [
        {
            "case_id": case_id,
            "company_label": label,
            "url": row["url"],
            "origin": row["origin"],
            "capture_method": row["capture_method"],
            "retrieved_at": row["retrieved_at"],
            "publisher_proof_url": row.get("publisher_proof_url"),
            "official_source_status": row["official_source_status"],
            "document_text": row["text"],
            "document_characters": len(row["text"]),
            "document_sha256_utf8": sha256(row["text"].encode("utf-8")),
        }
        for (case_id, label), row in zip(ORDER, selected, strict=True)
    ]


def safe_cost(access: PaidAccess) -> float | None:
    return access.estimated_cost()


async def verify_one(item: dict, settings: Settings, access: PaidAccess, budget: ModelBudget):
    source_doc = "platform_summary"
    summary = item["document_text"]
    job = JobCandidate(
        job_id=f"c2_{item['case_id']}",
        company=item["company_label"],
        title="저장된 실제 채용공고",
        position="저장 원문 조건 추출 실험",
        document_id="c2_saved_jd",
        source_url=item["url"],
        platform_summary=summary,
    )

    class ReadOnlySource:
        def document_stamp(self, document_id):
            return None

    lookup = DocumentLookup(ReadOnlySource(), job, 0, [], [])
    lookup.documents[source_doc] = summary
    profile = UserProfile(user_id=f"c2_{item['case_id']}")
    model = make_chat_model(settings)
    verifier = create_agent(
        model,
        tools=[],
        system_prompt=PROVISIONAL_PROMPT + "\n" + OUTPUT_RULES,
        response_format=ToolStrategy(VerificationResult),
        middleware=[enforce_search_budget],
        name="route-verification-c2-isolated",
    )

    started = datetime.now(UTC).isoformat()
    paid_token = active_paid_access.set(access)
    budget_token = active_budget.set(budget)
    try:
        with model_tracing(settings):
            result = await verifier.ainvoke(
                {"messages": [HumanMessage(content=summary)]},
                config={"recursion_limit": 4, "metadata": {"route_agent_stage": "verification"}},
            )
    finally:
        active_budget.reset(budget_token)
        active_paid_access.reset(paid_token)
    output = result.get("structured_response")
    if not isinstance(output, VerificationResult):
        raise RuntimeError("structured_response_missing_or_wrong_schema")
    issues = verification_issues(output, lookup, check_semantics=False, provisional=True)
    semantic = verification_issues(output, lookup, check_semantics=True, provisional=True)
    return {
        "case_id": item["case_id"],
        "started_at": started,
        "completed_at": datetime.now(UTC).isoformat(),
        "structured_output_success": True,
        "verification_validation_issues": issues,
        "semantic_validation_issues": semantic,
        "verification": output.model_dump(mode="json"),
        "validation_policy": "app.agents.policy.verification_issues; provisional=True",
    }


async def main() -> int:
    OUT.mkdir(parents=True, exist_ok=False)
    inputs = load_inputs()
    input_manifest = {
        "run_id": RUN_ID,
        "created_at": datetime.now(UTC).isoformat(),
        "execution_kind": "real_model_saved_document_verification_only",
        "source_file": str(SOURCE.relative_to(REPOSITORY_ROOT)),
        "source_file_sha256": sha256(SOURCE.read_bytes()),
        "documents": [
            {k: v for k, v in item.items() if k != "document_text"}
            for item in inputs
        ],
        "code_version": {
            "git_head": os.environ.get("C2_GIT_HEAD", "unknown"),
            "workflow_sha256": sha256((SERVICE_ROOT / "app/agents/workflow.py").read_bytes()),
            "schema_sha256": sha256((SERVICE_ROOT / "app/schemas/assessment.py").read_bytes()),
            "policy_sha256": sha256((SERVICE_ROOT / "app/agents/policy.py").read_bytes()),
            "harness_sha256": sha256(Path(__file__).read_bytes()),
        },
        "model": PAID_TEST_MODEL,
        "reasoning_effort": PAID_TEST_EFFORT,
        "scope": {
            "manager_calls": 0,
            "personal_calls": 0,
            "tavily_calls": 0,
            "model_response_limit": 20,
            "model_token_limit": 60000,
            "one_response_per_document": True,
            "source_policy": "All documents remain unverified; provisional prompt and evidence rules apply.",
        },
    }
    (OUT / "input-manifest.json").write_text(
        json.dumps(input_manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    settings = Settings(
        openai_model=PAID_TEST_MODEL,
        openai_reasoning_effort=PAID_TEST_EFFORT,
        langsmith_tracing=False,
        search_max_model_calls=20,
        search_max_tokens=60000,
    )
    missing = missing_model_settings(settings)
    if missing:
        raise RuntimeError("missing_model_settings:" + ",".join(missing))

    events = []
    access = PaidAccess(stage="public-jd", write=events.append)
    # The first sandboxed connection attempt consumed one slot from the approved
    # aggregate call ceiling. Its usage was unavailable because no response arrived.
    call_limit = int(os.environ.get("C2_REMAINING_CALL_LIMIT", "20"))
    budget = ModelBudget(max_calls=call_limit, max_tokens=60000)
    results = []
    try:
        for item in inputs:
            results.append(await verify_one(item, settings, access, budget))
    except BaseException as exc:
        result = {
            "run_id": RUN_ID,
            "status": "partial" if results else "failed",
            "failure_type": type(exc).__name__,
            "failure": str(exc)[:500],
            "completed_cases": results,
            "api_calls": access.model_calls,
            "tokens": {"input": budget.input_tokens, "output": budget.output_tokens},
        }
        (OUT / "report.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (OUT / "audit.jsonl").write_text(
            "\n".join(json.dumps(row, ensure_ascii=False) for row in events) + "\n",
            encoding="utf-8",
        )
        return 1

    report = {
        "run_id": RUN_ID,
        "status": "completed",
        "execution_kind": "real_model_saved_document_verification_only",
        "model": PAID_TEST_MODEL,
        "reasoning_effort": PAID_TEST_EFFORT,
        "api_calls": access.model_calls,
        "search_api_calls": 0,
        "personal_calls": 0,
        "manager_calls": 0,
        "usage": {
            "input_tokens": budget.input_tokens,
            "output_tokens": budget.output_tokens,
            "reasoning_tokens": budget.reasoning_tokens,
            "cached_input_tokens": budget.cached_input_tokens,
        },
        "estimated_cost_usd": safe_cost(access),
        "budget": {"max_model_responses_this_run": call_limit, "max_tokens": 60000},
        "cases": results,
    }
    (OUT / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (OUT / "audit.jsonl").write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in events) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({k: v for k, v in report.items() if k != "cases"}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
