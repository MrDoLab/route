"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { Calendar } from "@/components/calendar";
import { AgentSearch } from "@/components/agent-search";
import { AgentWorkspace, type StoredPosting } from "@/components/agent-workspace";
import { seoulToday } from "@/lib/dates";
import type { Job, JobDraft } from "@/lib/model";
import { importApprovedAgentProposal } from "@/lib/agent-import";
import { validateDraft } from "@/lib/validation";

type Evidence = { document_id: string; quote: string };
type Claim = { text: string; evidence: Evidence[] };
type Deadline = { status: string; date: string | null; time: string | null; timezone: string | null; evidence: Evidence[] };
type Role = Claim & { role_id: string; required: Claim[]; preferred: Claim[]; unrestricted_evidence: Evidence | null };
type Run = {
  company: string;
  position: string;
  previous_deadline: Deadline | null;
  condition_changes: string[];
  assessment: {
    run_id: string;
    event: { event_type: string; job_id: string };
    decision: { action: string; reason: string; reason_code: string };
    source_status: "confirmed" | "unverified" | "fixture" | null;
    source_reason: string | null;
    verification: null | { status: string; common_required: Claim[]; common_preferred: Claim[]; roles: Role[]; deadline: Deadline;
      conflicts: { field: string; sources: Evidence[]; resolution: Claim | null }[]; uncertainties: string[] };
    personalization: null | { roles: { role_id: string; eligibility: string; qualifications: { status: string; reason: string }[];
      capability_fit: { reason: string }; preference_fit: { reason: string }; career_value: { reason: string } }[] };
    sources: { document_id: string; kind: string; title: string | null; url: string | null }[];
    error: { message: string } | null;
    elapsed_ms: number;
    tool_calls: string[];
    retries: string[];
  };
};
type Approval = { run_id: string; status: string; reason: string | null; draft: JobDraft | null; calendar_job_id: string | null };
type View = { runs: Run[]; approvals: Approval[]; jobs: Job[]; step: number; total: number; playing: boolean; mode: string; postings: StoredPosting[]; profile_reassessment: boolean };

const actionLabels: Record<string, string> = { recommend: "추천", update: "변경 제안", silence: "침묵", hold: "보류" };
const statusLabels: Record<string, string> = { pending: "승인 대기", approved: "승인", rejected: "거절", completed: "실행 완료", failed: "실행 실패" };
const eventLabels: Record<string, string> = { job_discovered: "공고 발견", job_updated: "공고 변경", profile_updated: "프로필 변경" };
const eligibilityLabels: Record<string, string> = { eligible: "지원 자격 충족", ineligible: "지원 자격 미충족", unknown: "지원 자격 확인 필요" };

function deadlineText(value: Deadline | null) {
  return value?.date ? [value.date, value.time, value.timezone].filter(Boolean).join(" ")
    : value?.status === "rolling" ? "상시채용" : value?.status === "closed" ? "모집 종료" : "마감 미확인";
}
function Quotes({ claims }: { claims: Claim[] }) {
  if (!claims.length) return null;
  return <ul className="agent-evidence">{claims.map((claim, index) => <li key={index}>
    {claim.text && <strong>{claim.text}</strong>}
    {claim.evidence.map((e, i) => <blockquote key={i}>{e.quote}<cite>{e.document_id}</cite></blockquote>)}
  </li>)}</ul>;
}

export function AgentDemo({ localImportEnabled }: { localImportEnabled: boolean }) {
  const [data, setData] = useState<View>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [day, setDay] = useState<string>();
  const [monthOverride, setMonth] = useState<string>();
  const [openedId, setOpenedId] = useState<string>();
  const [importingId, setImportingId] = useState<string>();
  const [importMessages, setImportMessages] = useState<Record<string, string>>({});
  const today = seoulToday();

  const load = useCallback(async (signal?: AbortSignal) => {
    try {
      const response = await fetch("/api/agent-demo", { signal, cache: "no-store" });
      if (!response.ok) throw new Error("로컬 Agent 시연 서버에 연결할 수 없습니다.");
      const view = await response.json() as View;
      setData(view);
      setError("");
    } catch (cause) {
      if (!signal?.aborted) setError(cause instanceof Error ? cause.message : "상태를 읽지 못했습니다.");
    }
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    let timeout: ReturnType<typeof setTimeout>;
    async function poll() {
      await load(controller.signal);
      if (!controller.signal.aborted) timeout = setTimeout(() => void poll(), 1400);
    }
    void poll();
    return () => { controller.abort(); clearTimeout(timeout); };
  }, [load]);

  async function send(action: string, runId?: string) {
    setBusy(true);
    try {
      const response = await fetch("/api/agent-demo", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action, runId }),
      });
      if (!response.ok) throw new Error("요청을 처리하지 못했습니다. 재생 상태를 확인해 주세요.");
      const answer = await response.json();
      await load();
      if (answer.calendar_job_id && answer.draft?.deadlineDate) {
        const draft = validateDraft(answer.draft);
        if (draft.deadlineDate) { setMonth(draft.deadlineDate); setDay(draft.deadlineDate); }
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "처리 중 오류가 발생했습니다.");
    } finally { setBusy(false); }
  }

  async function importToRoute(run: Run, approval: Approval) {
    const assessment = run.assessment;
    setImportingId(approval.run_id);
    setImportMessages(current => ({ ...current, [approval.run_id]: "" }));
    try {
      const result = await importApprovedAgentProposal({
        proposalId: approval.run_id,
        status: approval.status,
        action: assessment.decision.action,
        sourceStatus: assessment.source_status,
        verificationStatus: assessment.verification?.status ?? null,
        eligible: !!assessment.personalization?.roles.some(role => role.eligibility === "eligible"),
        draft: approval.draft,
      });
      const notice = result.operation === "created" ? "기존 ROUTE 브라우저 저장소에 공고를 저장했습니다."
        : result.operation === "updated" ? "사용자가 승인한 변경을 기존 ROUTE 공고에 반영했습니다."
        : result.operation === "already_linked" ? "이 제안은 이미 같은 ROUTE 공고에 연결되어 있습니다."
        : "같은 공고가 있어 중복 등록하지 않고 기존 ROUTE 공고에 연결했습니다.";
      setImportMessages(current => ({ ...current, [approval.run_id]: result.relationSaved
        ? `${notice} Agent 승인 상태와는 별도 작업입니다.`
        : `${notice} 다만 Agent 제안 ID 연결 기록을 저장하지 못했습니다. 같은 제안으로 다시 가져와 연결을 복구할 수 있습니다.` }));
    } catch (cause) {
      setImportMessages(current => ({ ...current, [approval.run_id]: cause instanceof Error
        ? `ROUTE 저장 실패: ${cause.message} Agent 승인 결과는 유지됩니다.`
        : "ROUTE 저장에 실패했습니다. Agent 승인 결과는 유지됩니다." }));
    } finally { setImportingId(undefined); }
  }

  const jobs = data?.jobs.filter(job => {
    try { validateDraft(job); return true; } catch { return false; }
  }) ?? [];
  const opened = jobs.find(job => job.id === openedId);
  const date = monthOverride ?? jobs[0]?.deadlineDate ?? today;
  const year = Number(date.slice(0, 4));
  const month = Number(date.slice(5, 7)) - 1;

  return <main className="agent-demo">
    <div className="agent-demo-heading">
      <div><Link className="text-button" href="/">← ROUTE로 돌아가기</Link>
        <h1>내 조건에 맞는 공고 찾기</h1>
        <p className="muted">프로필에 맞는 채용 기회를 탐색하고 지원 조건과 추천 이유를 확인합니다. 버튼은 예시 흐름이며, 실제 탐색은 아래에서 따로 시작합니다.</p>
        <p className="muted">{localImportEnabled
          ? "공식 출처와 지원 자격이 확인된 추천은 승인 후 기존 ROUTE 일정으로 가져올 수 있습니다."
          : "추천 공고는 기존 ROUTE의 공고 등록에서 직접 추가해 지원 일정으로 관리할 수 있습니다."}</p>
      </div>
      <div className="agent-actions">
        <button className="button secondary" disabled={!data || busy || data.playing || data.step === data.total} onClick={() => void send("step")}>다음 예시</button>
        <button className="button primary" disabled={!data || busy || data.playing || data.step === data.total} onClick={() => void send("start")}>{data?.playing ? "재생 중…" : "예시 흐름 보기"}</button>
      </div>
    </div>
    {error && <p className="alert error" role="alert">{error}</p>}
    {data && <p className="muted" role="status">예시 흐름 {data.step}/{data.total} · {data.mode === "scripted" ? "가상 공고 · 실제 채용공고 아님" : "실제 공고 평가"}</p>}
    {data && <AgentWorkspace postings={data.postings} reassessing={data.profile_reassessment} refresh={load}/>}
    {data && <AgentSearch refreshCalendar={load}/>}
    <div className="agent-demo-grid">
      <section aria-labelledby="agent-events">
        <div className="section-heading"><h2 id="agent-events">이벤트와 제안</h2></div>
        {!data?.runs.length && <p className="agent-card muted">아직 처리된 이벤트가 없습니다.</p>}
        {data?.runs.map(run => {
          const a = run.assessment;
          const v = a.verification;
          const approval = data.approvals.find(p => p.run_id === a.run_id);
          const before = deadlineText(run.previous_deadline);
          const after = deadlineText(v?.deadline ?? null);
          return <article className="agent-card" key={a.run_id} id={`assessment-${a.run_id}`} aria-label={`${run.position} ${eventLabels[a.event.event_type] ?? a.event.event_type}`}>
            <div className="agent-card-header"><span>{eventLabels[a.event.event_type]}</span><span className="badge scheduled">{actionLabels[a.decision.action]}</span></div>
            <h3>{run.company} · {run.position}</h3>
            <p>{a.error?.message ?? a.decision.reason}</p>
            {v && <p className="muted">{a.source_status === "confirmed" ? "공식 발행처 확인" : a.source_status === "unverified" ? "잠정 분석 · 발행처 미확인" : a.source_status === "fixture" ? "가상 공고 자료 · 실제 공고 아님" : "출처 상태 확인 전"} · {after}</p>}
            {a.source_status === "unverified" && a.source_reason && <p className="muted">출처 확인: {a.source_reason}</p>}
            {v && run.previous_deadline && before !== after && <p className="agent-change" aria-label="변경된 마감">{before} → {after}</p>}
            {!!run.condition_changes.length && <details className="agent-details"><summary>변경된 지원 조건</summary>
              <ul>{run.condition_changes.map(item => <li key={item}>{item}</li>)}</ul>
            </details>}
            {v?.roles.map(role => {
              const personal = a.personalization?.roles.find(r => r.role_id === role.role_id);
              const provisionalEligibility = personal && a.source_status === "unverified"
                ? ({ eligible: "잠정 · 프로필 대비 적합", ineligible: "잠정 · 프로필 대비 미충족", unknown: "잠정 · 자격 확인 필요" } as const)[personal.eligibility]
                : personal ? eligibilityLabels[personal.eligibility] : "판단 보류";
              return <p key={role.role_id}><strong>{role.text.replace(/^#+\s*/, "")}</strong> · {provisionalEligibility}</p>;
            })}
            {a.source_status === "unverified" && a.personalization && <p className="muted" role="note">출처가 확인되지 않아 위 개인화 자격 결과도 잠정 판단이며, 지원 자격이 확정된 것은 아닙니다.</p>}
            {v && <details className="agent-details"><summary>{a.source_status === "unverified" ? "잠정 분석 근거" : "검증 근거 및 JD"}</summary>
              {a.sources.filter(s => s.kind !== "collected").map(s => <p key={s.document_id}>
                {s.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.title ?? s.document_id}</a> : s.title ?? s.document_id}
              </p>)}
              {v.uncertainties.map((item, i) => <p key={i}>{item}</p>)}
              <Quotes claims={[...v.common_required, ...v.common_preferred, { text: "", evidence: v.deadline.evidence }]}/>
              {v.roles.map(role => <div key={role.role_id}><h4>{role.text.replace(/^#+\s*/, "")}</h4>
                {!!role.required.length && <><p>필수 조건</p><Quotes claims={role.required}/></>}
                {role.unrestricted_evidence && <Quotes claims={[{ text: "지원 자격 제한 없음", evidence: [role.unrestricted_evidence] }]}/>}
                {!!role.preferred.length && <><p>우대 조건</p><Quotes claims={role.preferred}/></>}
                {a.personalization?.roles.find(r => r.role_id === role.role_id)?.qualifications.map((q, i) => <p key={i}>{q.reason}</p>)}
              </div>)}
              <Quotes claims={v.conflicts.map(c => ({ text: c.field, evidence: c.sources }))}/>
            </details>}
            {approval && <div className="agent-approval">
              <strong>{statusLabels[approval.status]}</strong>
              {approval.draft && approval.status === "pending" && <p>반영 대상 · {approval.draft.position}</p>}
              {approval.reason && <p>{approval.reason}</p>}
              {approval.status === "pending" && <div className="agent-actions">
                <button className="button primary" onClick={() => void send("approve", a.run_id)} disabled={busy}>승인 및 캘린더 반영</button>
                <button className="button secondary" onClick={() => void send("reject", a.run_id)} disabled={busy}>거절</button>
              </div>}
              {approval.status === "completed" && (a.decision.action === "recommend" || a.decision.action === "update") && <>
                {localImportEnabled && a.source_status === "confirmed" && v?.status === "verified"
                  && a.personalization?.roles.some(role => role.eligibility === "eligible") && <button
                    className="button secondary" onClick={() => void importToRoute(run, approval)}
                    disabled={importingId === approval.run_id}>
                    {importingId === approval.run_id ? "ROUTE에 저장 중…" : "기존 ROUTE 공고로 가져오기"}
                  </button>}
                {localImportEnabled && (a.source_status !== "confirmed" || v?.status !== "verified"
                  || !a.personalization?.roles.some(role => role.eligibility === "eligible")) && <p className="muted" role="note">
                    공식 출처·공고 검증·지원 자격이 모두 확인되지 않아 ROUTE 가져오기를 사용할 수 없습니다.
                  </p>}
                {!localImportEnabled && <p className="muted" role="note">계정 저장 경로가 이 시연에 연결되지 않아 기존 ROUTE 가져오기를 사용할 수 없습니다.</p>}
                {importMessages[approval.run_id] && <p className="muted" role="status">{importMessages[approval.run_id]}</p>}
              </>}
            </div>}
            <details className="agent-details"><summary>실행 기록</summary>
              <p>{a.decision.reason_code} · {a.elapsed_ms}ms</p><p>실행 ID {a.run_id}</p><p>공고 ID {a.event.job_id}</p>
              {!!a.tool_calls.length && <p>도구: {a.tool_calls.join(", ")}</p>}
              {!!a.retries.length && <p>재조회: {a.retries.join(", ")}</p>}
            </details>
          </article>;
        })}
      </section>
      <section aria-labelledby="agent-calendar">
        <div className="section-heading"><h2 id="agent-calendar">Agent 시연 캘린더</h2><span className="count-label">{jobs.length}</span></div>
        <Calendar readOnly year={year} month={month} today={today} selected={day ?? date} jobs={jobs} selectedIds={[]}
          onToggleSelection={() => {}} onMonth={delta => {
            const next = new Date(Date.UTC(year, month + delta, 1));
            setMonth(next.toISOString().slice(0, 10));
          }} onToday={() => { setMonth(today); setDay(today); }} onDay={setDay} onJob={job => setOpenedId(job.id)}/>
        <div className="agent-card">
          {opened && <p><strong>{opened.company} · {opened.position}</strong> · {opened.deadlineDate} {opened.deadlineTime}</p>}
          {jobs.length ? <ul className="agent-calendar-list">{jobs.map(job => <li key={job.id}>
            <button className="text-button" onClick={() => { setOpenedId(job.id); if (job.deadlineDate) { setMonth(job.deadlineDate); setDay(job.deadlineDate); } }}>
              {job.position} · {job.deadlineDate ?? "상시채용"}
            </button>
          </li>)}</ul> : <p className="muted">승인되어 등록된 일정이 없습니다.</p>}
        </div>
      </section>
    </div>
  </main>;
}
