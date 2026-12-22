"use client";

import { useCallback, useEffect, useState, type FormEvent } from "react";

type Observation = { signal: string; note: string; references: string[] };
type Step = {
  tool: string; query?: string; strategy?: string; status?: string; reason?: string; hypothesis?: string;
  observations?: Observation[]; references?: string[]; signals?: string[]; result_ids?: string[];
  duplicates?: number; new_candidates?: number; candidate_id?: string; outcome?: string;
};
type Candidate = { id: string; title: string; url: string; source: string; query: string; snippet: string;
  capture_status: string | null; capture_error?: string | null; outcome: string | null; reason: string | null; assessment_id: string | null;
  provisional_analysis: boolean };
type SearchRun = {
  id: string; mode: "offline" | "live"; status: "running" | "completed" | "partial";
  stop_reason: string | null; stop_detail: string | null; queries: number; pages: number; verifications: number;
  model_calls: number; tokens: number | null; duplicates: number; provisional_analyses: number; steps: Step[]; candidates: Candidate[];
  stage: "collection" | "verification" | "pipeline" | null;
  pool: { id: string; body_characters: number; official_source_status: string; probable_posting_group: string | null }[];
  collector_metrics?: Record<string, number>;
  tavily_credits: number | null;
  estimated_cost_usd: number | null;
};
type SearchView = { runs: SearchRun[]; live_available: boolean; verification_available: boolean };

const reasons: Record<string, string> = {
  planner_stop: "탐색 완료", no_verified_opportunities: "확인된 신규 지원 기회 없음",
  query_budget: "검색 횟수 한도", page_budget: "원문 조회 한도", verification_budget: "상세 검증 한도",
  model_call_budget: "탐색 실행 횟수 한도", token_budget: "요청 처리량 한도", time_budget: "실행 시간 한도",
  openai_response_incomplete: "모델 응답 미완료",
  no_results: "검색 결과 없음", search_source_failure: "검색 공급자 조회 실패", search_execution_error: "탐색 실행 오류",
  collection_complete: "후보 수집 완료",
};
const stageLabels: Record<NonNullable<SearchRun["stage"]>, string> = {
  collection: "후보 수집",
  verification: "저장 후보 검증",
  pipeline: "후보 수집 및 검증",
};
const strategyLabels: Record<string, string> = {
  KEYWORD: "첫 검색",
  PROFILE: "프로필 기반 검색",
  GENERALIZE: "범위 확장",
  SOURCE_SWITCH: "다른 출처 검색",
  REFORMULATE: "후속 검색어 조정",
};
const toolLabels: Record<string, string> = {
  read_search_history: "이전 검색 확인",
  inspect_search_results: "검색 결과 살펴보기",
  FOLLOW_LINK: "관련 공고 확인",
  VERIFY: "공고 검증",
  Duplicate: "중복 확인",
  "Eligibility Mismatch": "지원 자격 차이",
  "Vocabulary Discovery": "직무 표현 확인",
};
const stepStatusLabels: Record<string, string> = {
  ok: "완료",
  error: "오류",
  success: "완료",
};
const resultLabels: Record<string, string> = {
  eligible: "확인된 추천 · 승인 대기", ineligible: "제외 · 지원 자격 미충족", not_relevant: "제외 · 관련성 낮음", duplicate: "중복 · 개입 불필요",
  unverified: "검증 필요", listing: "관련 공고 목록", no_text: "본문 미확인 · 동적 페이지 가능",
  source_failure: "원문 조회 실패", unsupported: "지원하지 않는 자료 형식", no_results: "검색 결과 없음",
  closed: "제외 · 공식 모집 종료",
};
const captureLabels: Record<string, string> = {
  ACCESS_RESTRICTED: "사이트 접근 제한",
  FETCH_FAILED: "원문 연결 실패",
  DYNAMIC_BODY_UNAVAILABLE: "공개 렌더링 후에도 JD 본문 미확인",
  INVALID_SOURCE_DATA: "원문 형식 해석 실패",
};
const searchErrors: Record<string, string> = {
  SEARCH_PROFILE_REQUIRED: "워크스페이스에서 지원 프로필을 먼저 저장해 주세요.",
  SEARCH_TERMS_REQUIRED: "검색 키워드나 프로필의 희망 직무 또는 기술을 입력해 주세요.",
  LIVE_SEARCH_UNAVAILABLE: "실제 탐색 또는 검증이 이 시연 서버에 구성되지 않았습니다.",
  LIVE_SEARCH_BUDGET_EXHAUSTED: "이 시연 서버의 API 예산이 부족합니다.",
  LIVE_SEARCH_IN_PROGRESS: "다른 실제 탐색이 진행 중입니다.",
};

export function AgentSearch({ refreshCalendar }: { refreshCalendar: () => Promise<void> }) {
  const [view, setView] = useState<SearchView>();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [selectedRun, setSelectedRun] = useState("");
  const active = view?.runs[0];
  const shown = view?.runs.find(run => run.id === selectedRun) ?? active;
  const running = active?.status === "running";

  const load = useCallback(async (signal?: AbortSignal) => {
    const response = await fetch("/api/agent-demo?view=search", { cache: "no-store", signal });
    if (!response.ok) throw new Error("탐색 상태를 읽지 못했습니다.");
    setView(await response.json());
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const refresh = () => void load(controller.signal).catch(() => {
      if (!controller.signal.aborted) setError("탐색 상태를 읽지 못했습니다.");
    });
    refresh();
    const interval = running ? setInterval(refresh, 1300) : undefined;
    return () => { controller.abort(); clearInterval(interval); };
  }, [load, running]);

  useEffect(() => {
    if (active && active.status !== "running") void refreshCalendar();
  }, [active?.id, active?.status, refreshCalendar]);

  async function submit(payload: object) {
    setPending(true); setError("");
    try {
      const response = await fetch("/api/agent-demo", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!response.ok) {
        const { detail } = await response.json();
        throw new Error(searchErrors[detail] ?? "요청을 시작하지 못했습니다.");
      }
      setSelectedRun("");
      await load();
    } catch (cause) { setError(cause instanceof Error ? cause.message : "탐색을 시작하지 못했습니다."); }
    finally { setPending(false); }
  }

  function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const inputs = new FormData(event.currentTarget);
    const terms = (name: string) => String(inputs.get(name) ?? "").split(/[,\n]/)
      .map(term => term.trim()).filter(Boolean).slice(0, 6);
    const mode = inputs.get("mode");
    void submit({ action: "search", data: {
      keywords: terms("keywords"), industries: terms("industries"), live: mode !== "offline",
      collect_only: mode === "collect",
    } });
  }

  return <section className="agent-card agent-search" aria-labelledby="agent-search-title">
    <h2 id="agent-search-title">적응형 공고 탐색</h2>
    <form className="agent-form" onSubmit={start}>
      <div className="agent-form-row">
        <label>검색 키워드<input name="keywords" maxLength={240} placeholder="AI, 개발"/></label>
        <label>확인할 산업군<input name="industries" maxLength={240} placeholder="의료, 제조"/></label>
        <label>탐색 방식<select name="mode">
          <option value="offline">가상 공고 · 오프라인</option>
          {view?.live_available && <option value="collect">실제 웹 · 후보 수집</option>}
          {view?.live_available && view.verification_available && <option value="live">실제 웹 · 수집 및 검증</option>}
        </select></label>
      </div>
      <p className="muted">공고 URL은 ‘실제 공고 입력’에서 저장할 수 있습니다. 회사명·공고명 또는 직무는 검색어로 입력하세요. 키워드를 비우면 저장한 프로필의 희망 직무와 보유 기술에서 시작합니다.</p>
      <button type="submit" className="button primary" disabled={pending || running}>탐색 시작</button>
    </form>
    {error && <p role="alert">{error}</p>}
    {shown && <div aria-label="탐색 진행 및 결과">
      {view && view.runs.length > 1 && <label>탐색 실행
        <select value={shown.id} onChange={event => setSelectedRun(event.target.value)}>
          {view.runs.map(run => <option key={run.id} value={run.id}>{run.id}{run.id === active?.id ? " · 최근" : ""}</option>)}
        </select>
      </label>}
      <p role="status"><strong>{shown.mode === "offline" ? "오프라인 가상 탐색" : "실제 웹 탐색"}</strong> · {shown.status === "running" ? "진행 중" : reasons[shown.stop_reason ?? ""] ?? "종료"}</p>
      {shown.stage && <p>{running ? "현재 단계" : "실행 단계"} · {stageLabels[shown.stage]}</p>}
      <p>검색 {shown.queries}회 · 원문 조회 {shown.pages}회 · 중복 {shown.duplicates}건 · 잠정 검증 시도 {shown.provisional_analyses}건 · 상세 검증 시도 {shown.verifications}건</p>
      {shown.stage && <p>후보 {shown.pool.length}건 · 본문 확보 {shown.pool.filter(item => item.body_characters > 0).length}건 · 공식 발행처 확인 {shown.pool.filter(item => item.official_source_status === "confirmed" && item.body_characters > 0).length}건</p>}
      {shown.collector_metrics?.captures_attempted ? <p>
        본문 확보 {shown.collector_metrics.body_acquired}/{shown.collector_metrics.captures_attempted}
        {" · 기한 내 공식 공고와 직무 일치 "}{shown.collector_metrics.dated_open_official_matches}건
      </p> : null}
      {!running && view?.verification_available && view.runs
        .filter(run => run.stage === "collection" && run.status !== "running" && run.candidates.length)
        .map(run => <button type="button" className="button" key={run.id} disabled={pending}
          onClick={() => void submit({ action: "verifyCollection", runId: run.id })}>
          저장된 공고 {run.candidates.length}건 검증
        </button>)}
      {shown.stop_detail && <p>{shown.stop_detail}</p>}
      {!!shown.steps.length && <details open><summary>처음 요청한 검색과 후속 탐색</summary>
        <p className="muted">검색어별 결과와 이후 범위 확장을 순서대로 표시합니다. ‘검색 결과 없음’은 해당 검색어에서 결과를 찾지 못했다는 뜻입니다.</p><ol>
        {shown.steps.map((step, index) => <li key={index}>
          <strong>{(step.strategy && strategyLabels[step.strategy]) ?? step.strategy ?? toolLabels[step.tool] ?? step.tool}</strong> {step.query ?? step.candidate_id}
          {step.status && <span> · {resultLabels[step.status] ?? stepStatusLabels[step.status] ?? step.status}</span>}
          {step.outcome && <span> · {resultLabels[step.outcome]}</span>}
          {step.reason && <p>{step.reason}</p>}
          {step.hypothesis && <p>가상 JD 검색 가설 · {step.hypothesis}</p>}
          {!!step.signals?.length && <p>{step.signals.join(" · ")}</p>}
          {step.observations?.map((note, noteIndex) => <p key={noteIndex}>{toolLabels[note.signal] ?? note.signal} · {note.note} {note.references.join(", ")}</p>)}
          {!!step.result_ids?.length && <p>결과 {step.result_ids.join(", ")}</p>}
        </li>)}
      </ol></details>}
      {!!shown.candidates.length && <details open><summary>찾은 공고</summary><ul>
        {shown.candidates.map(item => <li key={item.id}>
          <strong>{item.title || item.id}</strong> · {item.id} · {item.source} · {item.provisional_analysis ? "잠정 분석 · 추천 및 일정 등록 불가" : resultLabels[item.outcome ?? item.capture_status ?? ""] ?? "검증 전"}
          {item.query && <p className="muted">발견된 검색어 · {item.query}</p>}
          {item.reason && <p>{item.reason}</p>}
          {item.capture_error && <p>{captureLabels[item.capture_error] ?? "조회 상태 · " + item.capture_error}</p>}
          {item.assessment_id && <a href={`#assessment-${item.assessment_id}`}>검증 결과 보기</a>}
          {shown.mode === "live" && /^https?:\/\//i.test(item.url) && <p><a href={item.url} target="_blank" rel="noreferrer">출처 열기</a></p>}
        </li>)}
      </ul></details>}
      {shown.status !== "running" && <details><summary>탐색 실행 기록</summary>
        <p>실행 ID {shown.id} · {shown.mode === "offline" ? "예시 처리 단계" : "모델 호출"} {shown.model_calls}회
          {shown.tokens !== null && ` · 토큰 ${shown.tokens.toLocaleString()}개`}</p>
        {shown.tavily_credits !== null && <p>Tavily {shown.tavily_credits} 크레딧
          {shown.estimated_cost_usd !== null && ` · 추정 USD ${shown.estimated_cost_usd.toFixed(4)}`}</p>}
      </details>}
    </div>}
  </section>;
}
