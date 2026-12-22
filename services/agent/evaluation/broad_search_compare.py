"""Independent, bounded comparison of Broad Search providers.

This experiment does not invoke ROUTE agents or change their trust policy. It
collects provider results, then uses the existing loopback SSRF-safe page
capture endpoint for the same small body-acquisition sample across providers.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import re
import sys
import uuid
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx
from openai import AsyncOpenAI

from app.config import SERVICE_ROOT, Settings
from app.search_provider import Hit, TavilyProvider

QUERY_BUNDLE = [
    "한국 학사 신입 Python 백엔드 개발자 정규직 채용",
    "한국 졸업예정자 Python 플랫폼 개발 인턴 채용",
    "한국 AI 플랫폼 서비스 개발자 신입 채용 Python",
    "한국 SaaS API 플랫폼 백엔드 신입 채용",
    "한국 주니어 클라우드 플랫폼 엔지니어 Python 채용",
    "한국 기업 공식 채용 홈페이지 플랫폼 백엔드 Python 개발자 신입",
]
MAX_RESULTS_PER_QUERY = 15
BODY_SAMPLE_PER_QUERY = 5
MAX_BODY_FETCHES = len(QUERY_BUNDLE) * BODY_SAMPLE_PER_QUERY * 3
OPENAI_MODEL = "gpt-6-luna"
OPENAI_EFFORT = "medium"
OPENAI_MAX_TOOL_CALLS_PER_RESPONSE = 1
OPENAI_MAX_OUTPUT_TOKENS = 2048
MAX_WEB_SEARCH_INPUT_TOKENS = 128_000
TAVILY_PAYG_PER_CREDIT = 0.008
OPENAI_INPUT_PER_MILLION = 0.10
OPENAI_CACHED_INPUT_PER_MILLION = 0.01
OPENAI_CACHE_WRITE_PER_MILLION = 0.125
OPENAI_OUTPUT_PER_MILLION = 0.50
OPENAI_WEB_SEARCH_PER_CALL = 0.01
TOTAL_ESTIMATE_LIMIT_USD = 1.00
STOP_MARGIN_USD = 0.10
SEOUL_TIMEZONE = timezone(timedelta(hours=9), name="Asia/Seoul")
OPENAI_TOOL = {
    "type": "web_search",
    "search_context_size": "low",
}

DATE_PATTERNS = (
    re.compile(r"(?<!\d)(20\d{2})[./-](\d{1,2})[./-](\d{1,2})(?!\d)"),
    re.compile(r"(20\d{2})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일"),
)
DEADLINE_LABEL = re.compile(
    r"모집\s*기간|접수\s*기간|지원\s*기간|신청\s*기간|채용\s*기간|마감|종료|기한|deadline|closing date|apply by",
    re.IGNORECASE,
)
CLOSED_MARKER = re.compile(
    r"모집\s*종료|채용\s*종료|접수\s*종료|지원\s*종료|마감\s*되었습니다|접수\s*마감|지원\s*마감|모집\s*마감|채용\s*마감|closed|expired",
    re.IGNORECASE,
)
OPEN_MARKER = re.compile(r"모집\s*중|채용\s*중|접수\s*중|currently hiring|applications open", re.I)
ALWAYS_OPEN_MARKER = re.compile(r"상시\s*(?:채용|모집)|rolling basis|open until filled", re.I)
TRACKING_KEYS = {"fbclid", "gclid", "ref", "referrer", "source", "from", "campaign"}


def utc_now() -> datetime:
    return datetime.now(UTC)


def write_json(path: Path, value: Any) -> None:
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
    )


def append_jsonl(path: Path, value: Any) -> None:
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(value, ensure_ascii=False, default=str) + "\n")
        stream.flush()


def load_profile() -> dict[str, Any]:
    path = SERVICE_ROOT / "fixtures" / "profiles" / "phase2_bachelor.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_deep_search_reference() -> dict[str, Any] | None:
    root = SERVICE_ROOT / ".agent-state" / "paid-tests" / "runs"
    reports = list(root.glob("*/web-expanded/report.json")) if root.exists() else []
    candidates = []
    for path in reports:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        result = report.get("result") or {}
        candidates.append(
            (
                str(result.get("started_at") or ""),
                {
                    "run_id": report.get("run_id"),
                    "status": report.get("status"),
                    "failure": report.get("failure"),
                    "model": report.get("model"),
                    "reasoning_effort": report.get("reasoning_effort"),
                    "model_calls": report.get("model_calls"),
                    "search_api_calls": report.get("search_api_calls"),
                    "usage": report.get("usage"),
                    "estimated_cost": report.get("estimated_cost"),
                    "result_status": result.get("status"),
                    "stop_reason": result.get("stop_reason"),
                    "queries": result.get("queries"),
                    "pages": result.get("pages"),
                    "hits": result.get("hits"),
                    "duplicates": result.get("duplicates"),
                    "verifications": result.get("verifications"),
                    "source": result.get("source"),
                    "artifact": str(path),
                },
            )
        )
    return max(candidates, key=lambda item: item[0])[1] if candidates else None


def openai_worst_case_cost() -> float:
    input_cost = MAX_WEB_SEARCH_INPUT_TOKENS * OPENAI_CACHE_WRITE_PER_MILLION / 1_000_000
    output_cost = OPENAI_MAX_OUTPUT_TOKENS * OPENAI_OUTPUT_PER_MILLION / 1_000_000
    return input_cost + output_cost + OPENAI_WEB_SEARCH_PER_CALL


def preflight_cost() -> dict[str, float]:
    basic = len(QUERY_BUNDLE) * TAVILY_PAYG_PER_CREDIT
    advanced = len(QUERY_BUNDLE) * 2 * TAVILY_PAYG_PER_CREDIT
    openai = len(QUERY_BUNDLE) * openai_worst_case_cost()
    return {
        "tavily_basic": basic,
        "tavily_advanced": advanced,
        "openai_web_search_worst_case": openai,
        "total_worst_case": basic + advanced + openai,
    }


def canonical_url(value: str) -> str:
    try:
        parts = urlsplit(value.strip())
    except ValueError:
        return value.strip()
    if parts.scheme.casefold() not in {"http", "https"} or not parts.hostname:
        return value.strip()
    host = parts.hostname.encode("idna").decode("ascii").casefold().rstrip(".")
    port = parts.port
    netloc = (
        host
        if port is None or (parts.scheme.casefold(), port) in {("http", 80), ("https", 443)}
        else f"{host}:{port}"
    )
    kept = []
    for key, item in parse_qsl(parts.query, keep_blank_values=True):
        lowered = key.casefold()
        if lowered.startswith("utm_") or lowered in TRACKING_KEYS:
            continue
        kept.append((key, item))
    query = urlencode(sorted(kept))
    return urlunsplit((parts.scheme.casefold(), netloc, parts.path.rstrip("/") or "/", query, ""))


def title_fields(
    title: str, page_company: str | None = None, page_title: str | None = None
) -> tuple[str | None, str | None, str]:
    if page_company or page_title:
        return page_company, page_title or title or None, "shared_page_extractor"
    value = re.sub(r"\s+", " ", title).strip()
    bracketed = re.match(r"^\[([^\]]{1,100})\]\s*(.*)$", value)
    if bracketed:
        return (
            bracketed.group(1).strip(),
            bracketed.group(2).strip() or None,
            "title_bracket_heuristic",
        )
    company_first = re.match(r"^(.{2,100}?)\s+채용(?:공고)?\s*[-:|｜]\s*(.{2,180})$", value, re.I)
    if company_first:
        return (
            company_first.group(1).strip(),
            company_first.group(2).strip(),
            "title_separator_heuristic",
        )
    job_first = re.match(
        r"^(.{2,180}?)\s+[-–—|｜]\s*([^|｜]{2,100}?)\s+채용(?:공고)?$", value, re.I
    )
    if job_first:
        return job_first.group(2).strip(), job_first.group(1).strip(), "title_separator_heuristic"
    return None, None, "unparsed_title"


def date_hits(text: str) -> list[tuple[date, int, int]]:
    hits: list[tuple[date, int, int]] = []
    for pattern in DATE_PATTERNS:
        for match in pattern.finditer(text):
            try:
                hits.append(
                    (date(*(int(part) for part in match.groups())), match.start(), match.end())
                )
            except ValueError:
                continue
    return sorted(hits, key=lambda item: item[1])


def extract_status_evidence(text: str, as_of: date) -> dict[str, Any]:
    clean = re.sub(r"\s+", " ", text or "").strip()
    deadline_date: date | None = None
    deadline_evidence: str | None = None
    for label in DEADLINE_LABEL.finditer(clean):
        start = max(0, label.start() - 55)
        end = min(len(clean), label.end() + 130)
        region = clean[start:end]
        hits = date_hits(region)
        if hits:
            deadline_date = hits[-1][0]
            deadline_evidence = region[:360]
            break
        if deadline_evidence is None:
            deadline_evidence = region[:360]
    closed_match = CLOSED_MARKER.search(clean)
    open_match = OPEN_MARKER.search(clean)
    always_match = ALWAYS_OPEN_MARKER.search(clean)
    status = "unknown"
    status_evidence = None
    if closed_match:
        status = "explicit_closed_claim"
        status_evidence = clean[
            max(0, closed_match.start() - 70) : min(len(clean), closed_match.end() + 100)
        ]
    elif deadline_date and deadline_date < as_of:
        status = "past_deadline_evidence"
        status_evidence = deadline_evidence
    elif always_match:
        status = "always_open_claim"
        status_evidence = clean[
            max(0, always_match.start() - 70) : min(len(clean), always_match.end() + 100)
        ]
    elif open_match:
        status = "open_claim_unconfirmed"
        status_evidence = clean[
            max(0, open_match.start() - 70) : min(len(clean), open_match.end() + 100)
        ]
    elif deadline_date:
        status = "deadline_found_open_status_unconfirmed"
        status_evidence = deadline_evidence
    return {
        "deadline_date": deadline_date.isoformat() if deadline_date else None,
        "deadline_evidence": deadline_evidence,
        "recruitment_status_signal": status,
        "status_evidence": status_evidence,
        "status_evidence_available": bool(status_evidence),
    }


def profile_relevance(text: str, profile: dict[str, Any]) -> dict[str, Any]:
    haystack = text.casefold()
    skills = [item for item in profile.get("skills", []) if isinstance(item, str) and item.strip()]
    skill_matches = [item for item in skills if item.casefold() in haystack]
    preferred_roles = [item for item in profile.get("preferred_roles", []) if isinstance(item, str)]
    role_terms: set[str] = {item.casefold() for item in preferred_roles if item.strip()}
    for role in preferred_roles:
        if any(token in role.casefold() for token in ("플랫폼", "platform")):
            role_terms.update(
                {"platform", "플랫폼", "backend", "back-end", "백엔드", "server", "서버", "api"}
            )
        if any(token in role.casefold() for token in ("서비스", "service")):
            role_terms.update({"service", "서비스"})
    role_matches = sorted(term for term in role_terms if term in haystack)
    if skill_matches and role_matches:
        label = "high_lexical_match"
    elif skill_matches or role_matches:
        label = "partial_lexical_match"
    else:
        label = "low_or_unknown_lexical_match"
    return {
        "label": label,
        "matched_skills": skill_matches,
        "matched_role_terms": role_matches,
        "method": "shared_transparent_lexical_heuristic",
    }


def source_rows_from_openai(
    payload: dict[str, Any], query: str, query_index: int, answer: str
) -> list[dict[str, Any]]:
    citations: dict[str, list[str]] = defaultdict(list)
    for item in payload.get("output", []):
        if item.get("type") != "message":
            continue
        for content in item.get("content", []):
            if content.get("type") != "output_text":
                continue
            rendered = content.get("text", "")
            for annotation in content.get("annotations", []):
                if annotation.get("type") != "url_citation":
                    continue
                citation = annotation.get("url_citation", {})
                url = citation.get("url")
                if not url:
                    continue
                start = max(0, int(citation.get("start_index", 0)) - 120)
                end = min(len(rendered), int(citation.get("end_index", 0)) + 120)
                citations[url].append(rendered[start:end])

    found: dict[str, dict[str, Any]] = {}
    for item in payload.get("output", []):
        if item.get("type") != "web_search_call":
            continue
        action = item.get("action") or {}
        source_list = action.get("sources") or item.get("sources") or []
        for source in source_list:
            if not isinstance(source, dict) or not isinstance(source.get("url"), str):
                continue
            url = source["url"]
            row = found.setdefault(
                url,
                {
                    "url": url,
                    "title": str(source.get("title") or ""),
                    "snippet": "",
                    "published_date": None,
                },
            )
            if not row["title"]:
                row["title"] = str(source.get("title") or "")
            row["snippet"] = row["snippet"] or str(
                source.get("snippet") or source.get("content") or ""
            )
            if source.get("published_date"):
                row["published_date"] = str(source["published_date"])
    for url, excerpts in citations.items():
        row = found.setdefault(
            url, {"url": url, "title": "", "snippet": "", "published_date": None}
        )
        if not row["snippet"]:
            row["snippet"] = " … ".join(excerpts[:2])[:700]
        row["citation_seen"] = True
        row["snippet_source"] = "openai_cited_context"
    rows = []
    for rank, source in enumerate(found.values(), start=1):
        if rank > MAX_RESULTS_PER_QUERY:
            break
        rows.append(
            {
                "provider": "openai_web_search",
                "query": query,
                "query_index": query_index,
                "rank": rank,
                "url": source["url"],
                "title": source["title"],
                "snippet": source["snippet"] or None,
                "snippet_source": "source_metadata" if source["snippet"] else None,
                "published_date": source["published_date"],
                "published_date_source": "web_search_source_metadata"
                if source["published_date"]
                else None,
                "citation_seen": bool(source.get("citation_seen")),
                "openai_answer": answer[:6000],
            }
        )
    return rows


def normalize_row(row: dict[str, Any], profile: dict[str, Any], as_of: date) -> dict[str, Any]:
    url = str(row.get("url", ""))
    title = str(row.get("title") or "")
    snippet = str(row.get("snippet") or "")
    company, job_title, title_method = title_fields(title)
    text = f"{title}\n{snippet}"
    status = extract_status_evidence(text, as_of)
    return {
        **row,
        "canonical_url": canonical_url(url),
        "company_name": company,
        "job_title": job_title,
        "company_job_extraction": title_method,
        "published_date_evidence": "provider_date_estimate" if row.get("published_date") else None,
        **status,
        "relevance": profile_relevance(text, profile),
        "source_status": "not_evaluated_by_search_comparison",
        "body_sampled": row.get("rank", 999) <= BODY_SAMPLE_PER_QUERY,
        "body_capture_status": "not_sampled",
        "body_capture_error": None,
        "body_characters": 0,
        "body_evidence_excerpt": None,
    }


def openai_usage(response: Any) -> tuple[dict[str, int | None], int]:
    usage = response.usage.model_dump(mode="json", exclude_none=True) if response.usage else {}
    details = usage.get("input_tokens_details") or {}
    output_details = usage.get("output_tokens_details") or {}
    result = {
        "input_tokens": usage.get("input_tokens"),
        "output_tokens": usage.get("output_tokens"),
        "cached_input_tokens": details.get("cached_tokens"),
        "cache_write_tokens": details.get("cache_write_tokens"),
        "reasoning_tokens": output_details.get("reasoning_tokens"),
    }
    payload = response.model_dump(mode="json", exclude_none=True)
    tool_calls = sum(
        1 for item in payload.get("output", []) if item.get("type") == "web_search_call"
    )
    return result, tool_calls


def openai_estimated_cost(usage: dict[str, int | None], tool_calls: int) -> float | None:
    required = (usage.get("input_tokens"), usage.get("output_tokens"))
    if any(value is None for value in required):
        return None
    input_tokens = int(usage["input_tokens"] or 0)
    output_tokens = int(usage["output_tokens"] or 0)
    cached = int(usage.get("cached_input_tokens") or 0)
    cache_write = int(usage.get("cache_write_tokens") or 0)
    cached = min(cached, input_tokens)
    cache_write = min(cache_write, input_tokens - cached)
    uncached = input_tokens - cached - cache_write
    token_cost = (
        uncached * OPENAI_INPUT_PER_MILLION
        + cached * OPENAI_CACHED_INPUT_PER_MILLION
        + cache_write * OPENAI_CACHE_WRITE_PER_MILLION
        + output_tokens * OPENAI_OUTPUT_PER_MILLION
    ) / 1_000_000
    return token_cost + tool_calls * OPENAI_WEB_SEARCH_PER_CALL


def capture_text(capture: Any) -> tuple[str, str | None, str | None]:
    posting = getattr(capture, "posting", None)
    if posting is None:
        return "", None, None
    parts = []
    if getattr(posting, "platform_summary", None):
        parts.append(posting.platform_summary)
    for document in getattr(posting, "documents", []):
        if getattr(document, "text", None):
            parts.append(document.text)
    text = "\n".join(parts)
    return text, getattr(posting, "company", None), getattr(posting, "title", None)


def evidence_excerpt(text: str, status: dict[str, Any]) -> str | None:
    value = status.get("status_evidence") or status.get("deadline_evidence")
    return value[:300] if value else None


async def collect_body_sample(
    rows: list[dict[str, Any]], settings: Settings, as_of: date, audit_path: Path
) -> dict[str, dict[str, Any]]:
    selected: dict[str, Hit] = {}
    for row in rows:
        if row["body_sampled"] and row["canonical_url"]:
            selected.setdefault(
                row["canonical_url"],
                Hit(url=row["url"], title=row["title"], snippet=row.get("snippet") or ""),
            )
    if len(selected) > MAX_BODY_FETCHES:
        selected = dict(list(selected.items())[:MAX_BODY_FETCHES])

    provider = TavilyProvider(settings)
    global_semaphore = asyncio.Semaphore(3)
    host_semaphores: dict[str, asyncio.Semaphore] = defaultdict(lambda: asyncio.Semaphore(1))
    results: dict[str, dict[str, Any]] = {}

    async def one(key: str, hit: Hit) -> None:
        host = (urlsplit(hit.url).hostname or "").casefold()
        async with global_semaphore, host_semaphores[host]:
            try:
                capture = await provider.fetch(hit)
                body, page_company, page_title = capture_text(capture)
                status = extract_status_evidence(f"{hit.title}\n{hit.snippet}\n{body}", as_of)
                company, job, method = title_fields(hit.title, page_company, page_title)
                result = {
                    "capture_status": capture.status,
                    "capture_error": capture.error_code,
                    "capture_error_scope": capture.error_scope,
                    "body_characters": len(body),
                    "body_acquired": capture.status == "ok" and bool(body),
                    "page_company": page_company,
                    "page_title": page_title,
                    "company_name": company,
                    "job_title": job,
                    "company_job_extraction": method,
                    **status,
                    "body_evidence_excerpt": evidence_excerpt(body, status),
                    "redirect_count": len(capture.redirects),
                    "redirect_hosts": [
                        urlsplit(item.to_url).hostname for item in capture.redirects
                    ],
                }
            except Exception as exc:
                result = {
                    "capture_status": "capture_exception",
                    "capture_error": type(exc).__name__,
                    "capture_error_scope": "runtime_or_transport",
                    "body_characters": 0,
                    "body_acquired": False,
                    "company_name": None,
                    "job_title": None,
                    "company_job_extraction": "unavailable",
                    "deadline_date": None,
                    "deadline_evidence": None,
                    "recruitment_status_signal": "unknown",
                    "status_evidence": None,
                    "status_evidence_available": False,
                    "body_evidence_excerpt": None,
                    "redirect_count": 0,
                    "redirect_hosts": [],
                }
            results[key] = result
            append_jsonl(
                audit_path,
                {
                    "event": "body_capture",
                    "canonical_url": key,
                    "capture_status": result["capture_status"],
                    "capture_error": result["capture_error"],
                    "body_characters": result["body_characters"],
                },
            )

    await asyncio.gather(*(one(key, hit) for key, hit in selected.items()))
    return results


def summarize(
    rows: list[dict[str, Any]], provider_names: list[str], body_results: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    output: dict[str, Any] = {}
    provider_urls: dict[str, set[str]] = {}
    for provider in provider_names:
        items = [row for row in rows if row["provider"] == provider]
        counts = Counter(row["canonical_url"] for row in items)
        provider_urls[provider] = set(counts)
        sampled = [row for row in items if row["body_sampled"]]
        sampled_unique = {row["canonical_url"] for row in sampled}
        capture_counts = Counter(
            (body_results.get(url) or {}).get("capture_status", "not_sampled")
            for url in sampled_unique
        )
        output[provider] = {
            "result_rows": len(items),
            "unique_canonical_urls": len(counts),
            "duplicate_result_rows_same_provider": sum(value - 1 for value in counts.values()),
            "possible_same_title_groups": len(
                {
                    row.get("title_duplicate_group")
                    for row in items
                    if row.get("title_duplicate_group")
                }
            ),
            "high_lexical_relevance_rows": sum(
                row["relevance"]["label"] == "high_lexical_match" for row in items
            ),
            "partial_lexical_relevance_rows": sum(
                row["relevance"]["label"] == "partial_lexical_match" for row in items
            ),
            "explicit_closed_or_past_deadline_rows": sum(
                row["recruitment_status_signal"]
                in {"explicit_closed_claim", "past_deadline_evidence"}
                for row in items
            ),
            "status_evidence_rows": sum(bool(row["status_evidence_available"]) for row in items),
            "published_date_rows": sum(bool(row.get("published_date")) for row in items),
            "body_sample_unique_urls": len(sampled_unique),
            "body_capture_status_counts": dict(capture_counts),
            "body_acquired_unique_urls": sum(
                1 for url in sampled_unique if (body_results.get(url) or {}).get("body_acquired")
            ),
        }
    overlap: dict[str, Any] = {}
    for left_index, left in enumerate(provider_names):
        for right in provider_names[left_index + 1 :]:
            shared = provider_urls[left] & provider_urls[right]
            union = provider_urls[left] | provider_urls[right]
            overlap[f"{left}__{right}"] = {
                "shared_exact_urls": len(shared),
                "jaccard": round(len(shared) / len(union), 4) if union else 0.0,
            }
    return {
        "providers": output,
        "cross_provider_exact_url_overlap": overlap,
        "unique_urls_across_all": len({row["canonical_url"] for row in rows}),
    }


def add_duplicate_groups(rows: list[dict[str, Any]]) -> None:
    url_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    title_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        url_groups[row["canonical_url"]].append(row)
        normalized_title = re.sub(r"[^a-z0-9가-힣]+", "", str(row.get("title") or "").casefold())
        if len(normalized_title) >= 12:
            title_groups[normalized_title].append(row)
    for key, members in url_groups.items():
        group_id = f"url-{uuid.uuid5(uuid.NAMESPACE_URL, key).hex[:12]}"
        providers = sorted({row["provider"] for row in members})
        for row in members:
            row["duplicate_url_group"] = group_id
            row["duplicate_url_provider_count"] = len(providers)
            row["duplicate_url_cross_provider"] = len(providers) > 1
            row["duplicate_url_same_provider"] = len(members) > len(providers)
    for key, members in title_groups.items():
        if len(members) < 2:
            continue
        group_id = f"title-{uuid.uuid5(uuid.NAMESPACE_OID, key).hex[:12]}"
        for row in members:
            row["title_duplicate_group"] = group_id
            row["title_duplicate_is_possible_only"] = True


async def request_tavily(
    client: httpx.AsyncClient,
    settings: Settings,
    query: str,
    query_index: int,
    depth: str,
    audit_path: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    expected_credit = 1 if depth == "basic" else 2
    event = {
        "provider": f"tavily_{depth}",
        "query": query,
        "query_index": query_index,
        "search_depth": depth,
        "max_results": MAX_RESULTS_PER_QUERY,
    }
    try:
        response = await client.post(
            "https://api.tavily.com/search",
            headers={"Authorization": f"Bearer {settings.tavily_api_key.get_secret_value()}"},
            json={
                "query": query,
                "search_depth": depth,
                "topic": "general",
                "max_results": MAX_RESULTS_PER_QUERY,
                "include_answer": False,
                "include_raw_content": False,
                "include_published_date": True,
                "include_usage": True,
                "auto_parameters": False,
            },
        )
        event["http_status"] = response.status_code
        response.raise_for_status()
        payload = response.json()
        usage = payload.get("usage") or {}
        credits = usage.get("credits") if type(usage.get("credits")) is int else None
        if credits is None:
            event.update({"status": "usage_unavailable", "request_id": payload.get("request_id")})
            append_jsonl(audit_path, {"event": "tavily_response", **event})
            return [], event
        event.update(
            {
                "status": "completed",
                "credits": credits,
                "request_id": payload.get("request_id"),
                "result_count": len(payload.get("results", [])),
            }
        )
        rows = []
        for rank, item in enumerate(payload.get("results", [])[:MAX_RESULTS_PER_QUERY], start=1):
            if not isinstance(item, dict) or not isinstance(item.get("url"), str):
                continue
            rows.append(
                {
                    "provider": f"tavily_{depth}",
                    "query": query,
                    "query_index": query_index,
                    "rank": rank,
                    "url": item["url"],
                    "title": str(item.get("title") or ""),
                    "snippet": str(item.get("content") or ""),
                    "snippet_source": "tavily_content",
                    "published_date": item.get("published_date"),
                    "published_date_source": "tavily_estimate"
                    if item.get("published_date")
                    else None,
                    "tavily_score": item.get("score"),
                }
            )
        event["expected_credit"] = expected_credit
        append_jsonl(audit_path, {"event": "tavily_response", **event})
        return rows, event
    except Exception as exc:
        event.update({"status": "failed", "error_type": type(exc).__name__})
        if isinstance(exc, httpx.HTTPStatusError):
            event["http_status"] = exc.response.status_code
        append_jsonl(audit_path, {"event": "tavily_response", **event})
        return [], event


async def request_openai(
    client: AsyncOpenAI,
    query: str,
    query_index: int,
    reference_time_kst: str,
    audit_path: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    prompt = (
        f"Reference time: {reference_time_kst} (Asia/Seoul).\n"
        f"Perform one live web search using this exact query, without adding domain filters: {query!r}.\n"
        "This is candidate discovery only. Do not decide whether a publisher is official or recommend a job. "
        "Return a compact cited list of recruiting pages you found. For dates, use only explicit page evidence; "
        "write unknown when absent. Do not claim that an unverified date or open status is confirmed."
    )
    event = {
        "provider": "openai_web_search",
        "query": query,
        "query_index": query_index,
        "model": OPENAI_MODEL,
        "reasoning_effort": OPENAI_EFFORT,
        "max_tool_calls": OPENAI_MAX_TOOL_CALLS_PER_RESPONSE,
        "search_context_size": "low",
        "max_output_tokens": OPENAI_MAX_OUTPUT_TOKENS,
    }
    try:
        response = await client.responses.create(
            model=OPENAI_MODEL,
            reasoning={"effort": OPENAI_EFFORT},
            tools=[OPENAI_TOOL],
            tool_choice="required",
            max_tool_calls=OPENAI_MAX_TOOL_CALLS_PER_RESPONSE,
            include=["web_search_call.action.sources"],
            max_output_tokens=OPENAI_MAX_OUTPUT_TOKENS,
            store=False,
            input=prompt,
        )
        payload = response.model_dump(mode="json", exclude_none=True)
        usage, tool_calls = openai_usage(response)
        cost = openai_estimated_cost(usage, tool_calls)
        answer = str(getattr(response, "output_text", "") or "")
        rows = source_rows_from_openai(payload, query, query_index, answer)
        input_tokens = usage.get("input_tokens")
        event.update(
            {
                "status": "completed"
                if cost is not None and tool_calls and input_tokens <= MAX_WEB_SEARCH_INPUT_TOKENS
                else "incomplete_or_unmetered",
                "response_id": getattr(response, "id", None),
                "response_status": getattr(response, "status", None),
                "tool_calls": tool_calls,
                "source_count": len(rows),
                "usage": usage,
                "estimated_cost_usd": cost,
                "answer": answer[:6000],
            }
        )
        append_jsonl(audit_path, {"event": "openai_response", **event})
        return rows, event
    except Exception as exc:
        event.update({"status": "failed", "error_type": type(exc).__name__})
        append_jsonl(audit_path, {"event": "openai_response", **event})
        return [], event


async def execute(output_dir: Path, skip_body_fetch: bool = False) -> dict[str, Any]:
    settings = Settings()
    missing = []
    if not settings.openai_api_key or not settings.openai_api_key.get_secret_value().strip():
        missing.append("OPENAI_API_KEY")
    if not settings.tavily_api_key or not settings.tavily_api_key.get_secret_value().strip():
        missing.append("TAVILY_API_KEY")
    if not skip_body_fetch and (
        not settings.route_agent_demo_token
        or not settings.route_agent_demo_token.get_secret_value().strip()
    ):
        missing.append("ROUTE_AGENT_DEMO_TOKEN (temporary local gateway token required)")
    if missing:
        raise RuntimeError("Missing required configured variable names: " + ", ".join(missing))

    worst_case = preflight_cost()
    if worst_case["total_worst_case"] >= TOTAL_ESTIMATE_LIMIT_USD - STOP_MARGIN_USD:
        raise RuntimeError(
            "Preflight worst-case cost is too close to the USD 1 limit; no provider request was sent."
        )

    output_dir.mkdir(parents=True, exist_ok=False)
    audit_path = output_dir / "audit.jsonl"
    raw_candidates_path = output_dir / "raw_candidates.jsonl"
    started = utc_now()
    profile = load_profile()
    deep_search_reference = load_deep_search_reference()
    as_of = started.astimezone(SEOUL_TIMEZONE)
    provider_events: list[dict[str, Any]] = []
    raw_rows: list[dict[str, Any]] = []

    append_jsonl(
        audit_path,
        {
            "event": "run_started",
            "run_id": output_dir.name,
            "started_at_utc": started.isoformat(),
            "reference_time_kst": as_of.isoformat(timespec="seconds"),
            "profile_fixture": "phase2_bachelor",
            "profile_fingerprint": __import__("hashlib")
            .sha256(json.dumps(profile, ensure_ascii=False, sort_keys=True).encode())
            .hexdigest(),
            "query_count": len(QUERY_BUNDLE),
            "result_limit_per_query": MAX_RESULTS_PER_QUERY,
            "body_sample_per_query": BODY_SAMPLE_PER_QUERY,
            "preflight_cost": worst_case,
        },
    )

    tavily_ok = True
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(45.0), follow_redirects=False, max_redirects=0
    ) as http:
        for query_index, query in enumerate(QUERY_BUNDLE, start=1):
            if not tavily_ok:
                break
            for depth in ("basic", "advanced"):
                rows, event = await request_tavily(
                    http, settings, query, query_index, depth, audit_path
                )
                provider_events.append(event)
                raw_rows.extend(rows)
                for row in rows:
                    append_jsonl(raw_candidates_path, row)
                expected = 1 if depth == "basic" else 2
                if event.get("status") != "completed" or event.get("credits") != expected:
                    tavily_ok = False
                    append_jsonl(
                        audit_path,
                        {
                            "event": "provider_stopped",
                            "provider": "tavily",
                            "reason": "request_failed_or_credit_usage_unexpected",
                            "query_index": query_index,
                            "depth": depth,
                        },
                    )
                    break

    openai_client = AsyncOpenAI(
        api_key=settings.openai_api_key.get_secret_value(), max_retries=0, timeout=60.0
    )
    openai_ok = True
    try:
        for query_index, query in enumerate(QUERY_BUNDLE, start=1):
            if not openai_ok:
                break
            rows, event = await request_openai(
                openai_client,
                query,
                query_index,
                as_of.isoformat(timespec="seconds"),
                audit_path,
            )
            provider_events.append(event)
            raw_rows.extend(rows)
            for row in rows:
                append_jsonl(raw_candidates_path, row)
            if event.get("status") != "completed" or event.get("tool_calls") != 1:
                openai_ok = False
                append_jsonl(
                    audit_path,
                    {
                        "event": "provider_stopped",
                        "provider": "openai_web_search",
                        "reason": "response_failed_unmetered_or_search_tool_not_called",
                        "query_index": query_index,
                    },
                )
            else:
                spent_openai = sum(
                    item.get("estimated_cost_usd", 0.0)
                    for item in provider_events
                    if item.get("provider") == "openai_web_search"
                )
                remaining = (len(QUERY_BUNDLE) - query_index) * openai_worst_case_cost()
                projected = (
                    sum(
                        item.get("credits", 0)
                        for item in provider_events
                        if item.get("provider", "").startswith("tavily_")
                    )
                    * TAVILY_PAYG_PER_CREDIT
                    + spent_openai
                    + remaining
                )
                if projected >= TOTAL_ESTIMATE_LIMIT_USD - STOP_MARGIN_USD:
                    openai_ok = False
                    append_jsonl(
                        audit_path,
                        {
                            "event": "provider_stopped",
                            "provider": "openai_web_search",
                            "reason": "cost_reserve_guard",
                            "query_index": query_index,
                            "projected_cost_usd": round(projected, 8),
                        },
                    )
    finally:
        await openai_client.close()

    rows = [normalize_row(row, profile, as_of.date()) for row in raw_rows]
    body_results: dict[str, dict[str, Any]] = {}
    if not skip_body_fetch and rows:
        body_results = await collect_body_sample(rows, settings, as_of.date(), audit_path)
        for row in rows:
            body = body_results.get(row["canonical_url"])
            if not body:
                row["body_capture_status"] = "not_sampled"
                continue
            row.update(body)
            row["body_capture_status"] = body.get("capture_status", "unknown")
            # Re-evaluate dates and status over the same captured page for every provider row.
            body_status = extract_status_evidence(
                "\n".join(
                    [
                        row.get("title") or "",
                        row.get("snippet") or "",
                        body.get("body_evidence_excerpt") or "",
                    ]
                ),
                as_of.date(),
            )
            if body_status["status_evidence_available"]:
                row["deadline_date"] = body_status["deadline_date"] or row.get("deadline_date")
                row["deadline_evidence"] = body_status["deadline_evidence"] or row.get(
                    "deadline_evidence"
                )
                row["recruitment_status_signal"] = body_status["recruitment_status_signal"]
                row["status_evidence"] = body_status["status_evidence"]
                row["status_evidence_available"] = True

    add_duplicate_groups(rows)
    provider_names = ["tavily_basic", "tavily_advanced", "openai_web_search"]
    summary = summarize(rows, provider_names, body_results)

    tavily_credits = sum(
        event.get("credits", 0)
        for event in provider_events
        if event.get("provider", "").startswith("tavily_")
    )
    tavily_cost = tavily_credits * TAVILY_PAYG_PER_CREDIT
    openai_cost_values = [
        event.get("estimated_cost_usd")
        for event in provider_events
        if event.get("provider") == "openai_web_search"
    ]
    openai_events = [
        event for event in provider_events if event.get("provider") == "openai_web_search"
    ]
    openai_cost_measured = len(openai_cost_values) == len(openai_events) and all(
        value is not None for value in openai_cost_values
    )
    openai_cost = (
        sum(value or 0.0 for value in openai_cost_values) if openai_cost_measured else None
    )
    all_openai_usage = [
        event.get("usage")
        for event in provider_events
        if event.get("provider") == "openai_web_search"
    ]
    usage_totals = {}
    for key in (
        "input_tokens",
        "output_tokens",
        "cached_input_tokens",
        "cache_write_tokens",
        "reasoning_tokens",
    ):
        values = [usage.get(key) for usage in all_openai_usage if usage]
        usage_totals[key] = (
            sum(value or 0 for value in values)
            if len(values) == len(all_openai_usage) and all(value is not None for value in values)
            else None
        )
    total_estimate = tavily_cost + (openai_cost or 0.0)
    tavily_events = [
        event for event in provider_events if event.get("provider", "").startswith("tavily_")
    ]
    tavily_cost_measured = all(
        event.get("status") == "completed" and type(event.get("credits")) is int
        for event in tavily_events
    )
    if not openai_cost_measured or not tavily_cost_measured:
        total_estimate = None

    for row in rows:
        row.pop("openai_answer", None)
    assessment_path = output_dir / "candidate_assessment.jsonl"
    with assessment_path.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    csv_path = output_dir / "candidate_assessment.csv"
    columns = [
        "provider",
        "query_index",
        "query",
        "rank",
        "url",
        "canonical_url",
        "title",
        "company_name",
        "job_title",
        "published_date",
        "published_date_source",
        "deadline_date",
        "deadline_evidence",
        "recruitment_status_signal",
        "status_evidence_available",
        "relevance_label",
        "matched_skills",
        "matched_role_terms",
        "duplicate_url_cross_provider",
        "body_sampled",
        "body_capture_status",
        "body_capture_error",
        "body_characters",
        "source_status",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **row,
                    "relevance_label": row.get("relevance", {}).get("label"),
                    "matched_skills": ", ".join(row.get("relevance", {}).get("matched_skills", [])),
                    "matched_role_terms": ", ".join(
                        row.get("relevance", {}).get("matched_role_terms", [])
                    ),
                }
            )

    ended = utc_now()
    report = {
        "run_id": output_dir.name,
        "status": "completed" if tavily_ok and openai_ok else "partial",
        "started_at_utc": started.isoformat(),
        "ended_at_utc": ended.isoformat(),
        "elapsed_seconds": round((ended - started).total_seconds(), 3),
        "reference_time_kst": as_of.isoformat(timespec="seconds"),
        "profile_fixture": "phase2_bachelor",
        "profile": profile,
        "deep_search_agent_reference": deep_search_reference,
        "query_bundle": QUERY_BUNDLE,
        "collection_policy": {
            "tavily_basic_advanced_same_exact_queries": True,
            "max_results_per_tavily_query": MAX_RESULTS_PER_QUERY,
            "openai_web_search_tool_call_limit_per_response": OPENAI_MAX_TOOL_CALLS_PER_RESPONSE,
            "openai_query_count_max": len(QUERY_BUNDLE),
            "official_domain_filter_applied": False,
            "source_status": "not_evaluated_by_search_comparison",
            "no_automatic_retries": True,
            "no_deep_agent_invocation": True,
            "body_capture_method": "shared local SSRF-safe capture endpoint; top five per provider/query; one fetch per exact canonical URL",
            "body_capture_skipped": skip_body_fetch,
            "body_sample_per_query_provider": BODY_SAMPLE_PER_QUERY,
            "max_shared_body_fetches": MAX_BODY_FETCHES,
            "body_text_saved": False,
            "evidence_excerpt_char_limit": 300,
        },
        "pricing_assumptions": {
            "tavily_payg_usd_per_credit": TAVILY_PAYG_PER_CREDIT,
            "tavily_basic_credits_per_request": 1,
            "tavily_advanced_credits_per_request": 2,
            "openai_luna_input_usd_per_million": OPENAI_INPUT_PER_MILLION,
            "openai_luna_cached_input_usd_per_million": OPENAI_CACHED_INPUT_PER_MILLION,
            "openai_luna_cache_write_usd_per_million": OPENAI_CACHE_WRITE_PER_MILLION,
            "openai_luna_output_usd_per_million": OPENAI_OUTPUT_PER_MILLION,
            "openai_web_search_usd_per_tool_call": OPENAI_WEB_SEARCH_PER_CALL,
            "actual_invoice_available": False,
        },
        "cost": {
            "preflight_worst_case_usd": worst_case["total_worst_case"],
            "tavily_credits_reported": tavily_credits,
            "tavily_payg_estimate_usd": round(tavily_cost, 8),
            "openai_usage": usage_totals,
            "openai_standard_estimate_usd": round(openai_cost, 8)
            if openai_cost is not None
            else None,
            "total_estimate_usd": round(total_estimate, 8) if total_estimate is not None else None,
            "metering_complete": openai_cost_measured and tavily_cost_measured,
            "within_usd_1_limit": total_estimate is not None
            and total_estimate < TOTAL_ESTIMATE_LIMIT_USD,
        },
        "provider_runs": provider_events,
        "comparison": summary,
        "artifacts": {
            "raw_candidates_jsonl": raw_candidates_path.name,
            "candidate_assessment_jsonl": assessment_path.name,
            "candidate_assessment_csv": csv_path.name,
            "audit_jsonl": audit_path.name,
        },
        "evaluation_limits": [
            "Search snippets and date metadata are discovery evidence, not official confirmation.",
            "Lexical relatedness is a transparent heuristic, not a qualification judgment.",
            "Status evidence is not proof that a posting is currently open.",
            "Body acquisition is sampled at the top five results per query/provider; unsampled pages remain unknown.",
            "No job was promoted to recommendation and no calendar action was executed.",
        ],
    }
    write_json(output_dir / "report.json", report)
    append_jsonl(
        audit_path,
        {
            "event": "run_finished",
            "status": report["status"],
            "total_estimate_usd": report["cost"]["total_estimate_usd"],
            "row_count": len(rows),
            "unique_url_count": summary["unique_urls_across_all"],
        },
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument(
        "--skip-body-fetch",
        action="store_true",
        help="Skip shared page capture; do not use for the full comparison.",
    )
    parser.add_argument(
        "--plan",
        action="store_true",
        help="Print the query plan and worst-case cost without sending requests.",
    )
    args = parser.parse_args()
    if args.plan:
        print(
            json.dumps(
                {
                    "profile_fixture": "phase2_bachelor",
                    "queries": QUERY_BUNDLE,
                    "provider_requests": {
                        "tavily_basic": len(QUERY_BUNDLE),
                        "tavily_advanced": len(QUERY_BUNDLE),
                        "openai_web_search": len(QUERY_BUNDLE),
                    },
                    "max_results_per_tavily_query": MAX_RESULTS_PER_QUERY,
                    "body_sample_per_query_provider": BODY_SAMPLE_PER_QUERY,
                    "cost_upper_bound": preflight_cost(),
                    "usd_limit": TOTAL_ESTIMATE_LIMIT_USD,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    run_id = uuid.uuid4().hex
    output_dir = args.output_dir or (
        SERVICE_ROOT / ".agent-state" / "broad-search-comparison" / run_id
    )
    try:
        report = asyncio.run(execute(output_dir, skip_body_fetch=args.skip_body_fetch))
    except Exception as exc:
        print(f"Comparison stopped before completion: {type(exc).__name__}", file=sys.stderr)
        return 1
    print(
        json.dumps(
            {
                "run_id": report["run_id"],
                "status": report["status"],
                "report": str(output_dir / "report.json"),
                "candidate_rows": report["comparison"]["unique_urls_across_all"],
                "total_estimate_usd": report["cost"]["total_estimate_usd"],
            },
            ensure_ascii=False,
        )
    )
    return 0 if report["status"] == "completed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
