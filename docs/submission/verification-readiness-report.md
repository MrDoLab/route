# ROUTE 검증 및 제출 준비 보고서

검증 기준: `docs/architecture/ROUTE-agent-design-contract.md`, 현재 코드, 기존 로컬 실행 기록. 작성일 기준: 2026-12-22 (Asia/Seoul).

## 판정 요약

- **구현·환경 상태:** 부분 정상. 잠금 의존성, Ruff, Frontend 타입/단위 테스트, 로컬 HTTPS 캡처 게이트웨이는 확인했다. Agent pytest 6개는 애플리케이션 로직까지 가지 못하고 Windows asyncio socketpair 생성에서 실패했다.
- **실제 400K E2E:** 실행 자체는 완료됐으나 사용자 작업 완수에는 실패했다. 검색 6회, 페이지 조회 10회, 상세 검증 0건, 적격 추천 0건이었다.
- **핵심 설계 한계:** Search Agent는 새 기업·출처를 찾고 출처 탐색으로 바꿀 수 있다. 하지만 설정된 신뢰 시작점과 연결되지 않는 새 기업의 자기 주장만으로 발행처를 확인하지 못한다. 이 경우 현재는 JD 상세 검증 진입 전 보류된다.
- **비용:** 새 400K 실행의 보고서 추정 비용은 **USD 0.05597524**다. 공급사 청구서가 아니라 로컬 보고서의 계산값이다. 추가 유료 실행은 하지 않았다.

## Phase 1 · 실행 환경 및 회귀 검증

| 확인 항목 | 실제 실행 | 결과 |
|---|---|---|
| Agent 잠금 의존성 | `uv sync --locked --offline --dry-run` | 75개 resolved, 73개 checked, 변경 없음. uv.lock 기준에서 로컬 설치 복구가 필요하지 않음을 확인 |
| 전체 Agent 테스트 | 전체 pytest, workspace 내 임시 경로 및 pytest 캐시 플러그인 비활성화 | **153 passed, 6 failed, 11 deselected**. 실패 6건 모두 `TestClient` 초기화 과정의 Windows Proactor `socket.socketpair()`에서 `WinError 10014`; 테스트 assertion 이전 실패 |
| 실패 원인 분리 | socketpair 오류 위치와 단독 asyncio probe 비교 | 오류는 테스트 앱의 판정 assertion이 아니라 실행 환경의 loopback/socketpair 경계에서 발생했다. `asyncio.run(asyncio.sleep(0))`는 통과했지만 socketpair를 재현하지는 않는다. 상승 권한 실행에서도 같은 pytest 오류가 남아 있어 Windows 일반 PowerShell 또는 CI에서 재확인이 필요하다. 환경 요인으로 보이지만 이 실행만으로 확정하진 않는다 |
| 단독 재현 | `test_parallel_requests_do_not_fetch_or_verify_the_same_candidate_twice` 단독 실행 | `1 passed`. 전체 실행 중 경쟁/환경 영향을 받았을 가능성이 있으나 전체 6건을 코드 문제가 아니라고 단정하지 않는다 |
| 변경 영역 회귀 | 예산·이력·검색 제한 관련 집중 테스트 | **4 passed** |
| Ruff | `uv run --locked ruff check .` | 통과 |
| 포맷 | `uv run --locked ruff format --check .` | 62개 파일 포맷 검사 통과 |
| Frontend 잠금 | `npm ci --dry-run --ignore-scripts --offline` | dry-run 통과. 설치/파일 변경은 하지 않음 |
| Frontend 타입 | `npm run typecheck` | 통과 |
| Frontend 테스트 | `npm test` | **18 test files passed, 1 skipped; 441 passed, 1 skipped**. 보안 테스트 포함 |
| Next 의존성 | `npm ls --depth=0` | 직접 의존성 연결 확인. `@emnapi/runtime`, `@img/sharp-wasm32` 2개 extraneous 항목은 남아 있으나 삭제하지 않음 |
| 브라우저 E2E | Playwright E2E | 실행하지 않음. `ROUTE_AGENT_MVP_E2E`와 시연 서버가 필요한 별도 경로 |

### 외부 HTTPS 및 Next 캡처 게이트웨이

- 외부 공개 URL `https://careers.daangn.com/` 직접 HEAD 응답: **HTTP 200**.
- 동일 로컬 실행 환경의 Next 캡처 게이트웨이에 이 공개 페이지를 전달한 결과: `listing`, 문서 본문 0개, 링크 7개, 게시자 식별 메타데이터 반환.
- 따라서 공개 페이지 조회와 링크 추출 경로는 작동했다. 다만 이 페이지는 채용 목록 페이지였으며 JD 본문 수집 성공으로 세지 않았다.
- 테스트 후 직접 띄운 Next 및 Agent 프로세스는 종료했다. 게이트웨이 토큰 값은 읽거나 보고하지 않았다.

## Phase 2 · 승인된 실제 400K E2E

- 실행 ID: `4a5fbfb5-654e-4d04-8558-545fd4277968`
- 저장 위치: `services/agent/.agent-state/paid-tests/runs/4a5fbfb5-654e-4d04-8558-545fd4277968/web-expanded/`
- 실행한 명령:

```powershell
uv run --locked --offline python -m app.paid_test web-expanded --approve-stage web-expanded --run-id 4a5fbfb5-654e-4d04-8558-545fd4277968 --approve-run-id 4a5fbfb5-654e-4d04-8558-545fd4277968
```

- GPT-6 Luna, medium, Responses API, bachelor fixture, 과거 검색 이력 3건 사용.
- 제한: 토큰 400,000, 실행 600초, 모델 호출 80회, 검색 25회, 원문 조회 50회, 상세 검증 5건.
- 결과: `completed`는 실행 프로세스가 정상 종료했다는 뜻이다. `stop_reason=no_verified_opportunities`; 검증 작업은 완료되지 않았다.
- 사용량: 모델 호출 21회, Tavily 검색 6회, 페이지 조회 10회, 상세 검증 0회. 실행 약 74.5초.
- 토큰: 입력 267,659, 출력 4,745(이 중 reasoning 1,496), cached input 241,639, cache write 23,374. Cached input은 입력 토큰의 부분집합이다. 보고서상 입력+출력 합은 272,404.
- 사용량 추정 비용: OpenAI USD 0.00797524, Tavily USD 0.048, 합계 **USD 0.05597524**. 청구 금액은 확인하지 않았다.
- 결과: 검색 hit 30, URL 후보 59, 후보 내부 중복 카운트 0, source-unconfirmed 10, eligible/ineligible 상세 판정 각 0. URL 후보 59개를 공고 59건 또는 신규 기회 59건으로 세지 않는다.
- 승인 없이 캘린더·지원 등 외부 행동은 하지 않았다.

## Phase 3 · 실제 Agent 행동 분석

사용된 bachelor fixture는 졸업 상태 `graduated`, 선호 경력 수준 신입, 정규직/인턴, 한국 지역이다. 실제 사용자 개인정보나 실제 이력은 적용하지 않았다. 이전 검색 이력 3개(run `5eab…`, `9fbb…`, `f281…`)가 `prior_web_search_history_loaded`와 `read_search_history`에 기록됐다. 첫 관측은 이전 결과의 실패·경력/종료 편중을 요약하고 어휘와 신규 출처를 탐색하도록 제안했다.

| 순서 | 질의·전략 | 출처 조건 및 관측 | 후속 행동과 결과 |
|---:|---|---|---|
| 1 | `한국 신입 Python API 서비스 개발자 정규직 인턴 채용` · REFORMULATE | include/exclude 없음. Careerly, SmartRecruiters, BaroAI, Indeed, JobKorea 결과. 경력 3년 이상·해외·종료 공고가 섞임 | 데이터 엔지니어·파이프라인이라는 인접 업무 표현을 선택 |
| 2 | `한국 신입 Python 데이터 엔지니어 파이프라인 개발 채용` · SPECIALIZE | include/exclude 없음. Remember, Dentbird, Hecto, Wanted 결과. `job_9`는 신입 파이프라인 후보로 관측 | Dentbird 원문 fetch는 `no_text`, 출처 미확인. Python AI 응용·자동화 표현과 다른 공개 출처로 이동 |
| 3 | `한국 신입 Python AI 응용 자동화 개발자 인턴 채용` · SPECIALIZE | include/exclude 없음. BeBee, Seoulstart, Saramin, Wanted, Zighang 결과 | BinaWoo·Bering Lab·Sendbird 후보는 제3자 게시물. 출처·JD 확인이 부족해 보류 |
| 4 | `LG경영개발원 AI Engineer Internship Agentic AI Backend 채용 공식` · SOURCE | include `lg.com`, `lgacademy.co.kr`, `lgcorp.com`; 결과 호스트 `careers.lg.com` | AI/비전/Agent 후보가 나왔으나 fetch가 `no_text`; 상세 요건 및 마감 미확인 |
| 5 | `Sendbird AI Agent Engineer Intern Seoul careers official job 2027` · SOURCE | 도메인 필터 없음. Jobera·Techstars·LinkedIn·투자사 게시판 등의 제3자 결과 | 공식 채용 호스트가 결과에 없자 `sendbird.com` 자체를 다음 검색 대상으로 선택 |
| 6 | `site:sendbird.com careers AI Agent Engineer Intern Seoul Sendbird` · SOURCE | include `sendbird.com`; exclude 없음 | Sendbird careers 목록/리디렉션을 얻었지만 실제 JD 본문, 직무 식별자 및 마감은 확인하지 못함. 세부 검증 진입 없음 |

### 적응성, 후보 및 작업 완수

- **실제로 반영된 관측:** 1회차의 경력직·해외·종료 편중 → 파이프라인 어휘, 2회차 후보의 본문 미확보 → AI 응용/자동화 어휘 및 다른 출처, Sendbird 제3자 게시 → 기업 공식 사이트 검색으로 이어졌다. 검색어 변경과 출처 탐색 변경이 둘 다 있었다.
- **새 기업·직무:** 실제 결과에 LG Careers의 AI/비전/Agent 역할과 Sendbird AI Agent 인턴 표현 등이 등장했다. 검색에서 새로운 이름을 봤다는 뜻이며 공고의 현재 모집 또는 적격성을 확인했다는 뜻은 아니다.
- **최신성:** 2025 H2로 표시된 과거 후보와 명시적 마감 후보는 실행 기준일보다 오래됐거나 종료로 관측돼 후속 검색에서 제외됐다. 모든 hit의 최신 상태를 확정한 것은 아니다.
- **중복:** report의 canonical 중복 카운트는 0이지만, 모델 observation은 관련 없거나 종료된 항목도 `Duplicate` 신호로 기록했다. 이는 URL 중복률 0과 의미상 중복/저품질 신호의 차이다.
- **원문:** Dentbird `no_text`, LG Careers `no_text`, Sendbird `listing`/리디렉션이 상세 검증을 막았다. Search Agent는 후보와 이유를 남겼지만 JD 인용이나 사용자 자격 결과는 내지 않았다.
- **개인화·최종 제공:** 상세 검증이 0이라 Personal 판단과 추천이 없다. 사용자에게 제시 가능한 결과는 “확인 가능한 적격 공고가 아직 없음”과 미확인 사유다. 후속 행동이나 캘린더 반영은 없다.

### 검증 reserve 및 종료 연결

코드상 `reserve_verification`은 live 요청이며 official-domain 설정이 존재할 때 활성화된다. 실제 보호 토큰/호출량은 `_sync_verification_reserve()`에서 `_can_detail_verify()`를 만족하는 미처리 후보가 있을 때만 반영한다. 즉 설정만 존재한다고 reserve가 항상 차감되지는 않는다.

과거 200K run `9fbb…`에서는 다음 요청 직전 남은 총예산이 113,904였지만, 40%인 80,000을 검증용으로 보전했다. 다음 모델 요청은 입력 추정 26,975 + 출력 예약 3,072 + 안전 여유 5,523 = **35,570**이었다. 일반 탐색에 쓸 수 있던 33,904(113,904−80,000)보다 커서 `verification_reserve`로 차단됐다. run `5eab…`도 남은 107,172 중 일반 사용 가능량 27,172가 다음 예약 37,837보다 작아 같은 종류로 막혔다.

이 예약은 상세 검증을 완료했다는 지표가 아니다. 두 200K run은 `verification_handoff`가 `verification_reserve` 이유로 기록됐지만 보고서 상세 검증은 0건이었다. handoff 동안 fetch된 후보는 원문/출처 미확인, 목록, 실패 상태였고 `verify_job_candidate` 실행은 없었다. 사전 reserve 후보 조건과 캡처 후 실제 문서 준비 조건 사이에 간격이 있었다.

400K run의 마지막 `verification_handoff` 기록은 `planner_stop`이다. 이는 결과 단계에서 Search Agent가 멈추기로 선택했다는 실행 기록이지 상세 검증 도구 호출이 아니다. `verify_job_candidate` 호출은 0건이고, reserve 차단 이벤트도 0건이었다. 따라서 이 run의 0건은 reserve 차단 때문이 아니라 검증 가능한 후보를 확보하지 못한 채 planner가 종료한 결과다.

## Phase 4 · 공식 출처 신뢰 정책 독립 검증

| 사례 | 현재 판정 경로 | 확인된 정책 결과 |
|---|---|---|
| 기존 신뢰 도메인 밖 새 기업의 자체 careers 페이지 | 페이지의 JSON-LD/메타데이터/회사명은 publisher identity 단서로 기록. 그러나 이를 신뢰 시작점으로 쓰지 않음 | 독립적으로 확인된 링크 근거가 없으면 `unverified`, 상세 검증/추천 차단 |
| 신뢰된 기업 페이지에서 외부 채용 솔루션으로 실제 링크 | 캡처된 링크·리디렉션, 기업명, 링크 텍스트/직무, 공고 식별자 확인 | 해당 기업·공고 관계만 `confirmed`. 외부 솔루션 전체 도메인에는 신뢰를 확대하지 않음 |
| 일반 채용 플랫폼 게시물 | 검색 결과와 페이지 본문을 얻어도 고용주 공식 링크가 없으면 별도 신뢰 불가 | 후보로 보존하되 source-unconfirmed/hold |
| 발행처 또는 직무/식별자를 대조하기 어려움 | 링크 경로·게시자 정보를 서버가 확인할 수 없음 | 보류. 모델의 말이나 페이지 자기 주장으로 확정하지 않음 |

오프라인 회귀 테스트는 새 publisher 자체 주장 차단, 처음 본 publisher를 검색 후보로 보존, 신뢰된 publisher에서 외부 ATS로 이어지는 공고 한 건의 관계 확인, 그 ATS 도메인 신뢰가 다른 기업에 확장되지 않는 경우를 검증한다.

**결론:** 새 기업을 검색하고 페이지를 조회할 수는 있지만, 신뢰 목록 밖에서 출발한 기업 자체 사이트가 자기 자신을 증명하는 경로는 없다. 설정된 신뢰 루트 또는 그 루트가 확인한 공고별 실제 링크가 없으면 구조적으로 확정할 수 없다. 이는 보안 정책에 부합하지만 “개발자 설정 없이 어떤 새 기업도 공식 확인” 목표를 완전히 만족하지 못한다.

대안은 저장 상태를 분리하는 것이다: `capture_status`(원문 확보/목록/차단), `publisher_status`(confirmed/unverified), `jd_readiness`(잠정 추출 가능/불가), `verification_status`(사실·근거 확인), `eligibility`(eligible/ineligible/unknown), `decision`(recommend/hold/silence). 미확인 출처에서 잠정 JD를 읽는 것을 허용하더라도 지원 자격과 추천은 unknown/hold에 묶고, 독립 발행 근거가 생기기 전 외부 행동을 막을 수 있다. 이번 작업에서는 구조 변경을 하지 않았다.

## Phase 5 · 저장된 실험 종합 비교

| 실행 | 자료와 종료 | 모델 / 검색 / 조회 / 상세 검증 | 결과 핵심 | 보고서 비용 추정 |
|---|---|---:|---|---:|
| Tool | 실제 모델 연결 확인, completed | 1 / 0 / 0 / 0 | Responses Tool 연결 성공. 탐색 평가 아님 | $0.00001470 |
| Corpus | 실제 모델 + 가상 corpus, partial `token_budget` | 6 / 3 / 2 / 1 | 가상 후보 5, 적격 1. 공개 웹 성과로 해석 금지 | $0.00110790 |
| Web 60K | 실제 모델 + Tavily, partial `token_budget` | 5 / 2 / 1 / 0 | 후보 URL 18, 검증 0 | $0.01835337 |
| Web-expanded 200K A (`5eab…`) | 실제 모델 + 웹, `no_verified_opportunities` | 14 / 5 / 10 / 0 | URL 후보 55, report duplicate 4, 미확인 출처 8 | $0.04380065 |
| Web-expanded 200K B (`9fbb…`) | 실제 모델 + 웹, `no_verified_opportunities` | 14 / 6 / 8 / 0 | URL 후보 27, report duplicate 3, 검증 0; 다음 호출 reserve block | $0.05177613 |
| Web-expanded 400K (`4a5f…`) | 실제 모델 + 웹, `no_verified_opportunities` | 21 / 6 / 10 / 0 | 검색 hit 30, URL 후보 59, report duplicate 0, 미확인 출처 10 | $0.05597524 |

실패한 네트워크 run `2a2c…`는 OpenAI 연결 오류로 토큰 사용량이 null이며, 보고서 비용도 산출되지 않았다. 이 실행은 추가 성공이나 모델 판단 오류로 세지 않는다.

여섯 개 성공 보고서의 비용 추정 합은 **USD 0.17102799**다. 이는 저장 보고서별 계산의 합이지 청구 내역이 아니다. 200K와 400K는 코드 버전·실행 이력·상태가 같지 않고, corpus는 가상 자료다. 따라서 예산 증가가 후보 수 또는 성능을 개선했다는 인과 결론은 내릴 수 없다.

- 검색 자율성: 실제 로그에서 질의 및 출처 탐색 변경을 확인했다.
- 새 기회: 새로운 기업/직무 표현은 발견됐지만 현재 모집 여부와 공식 원문까지 확인된 적격 기회는 0건이다.
- 작업 완수: 웹 실행 3건에서 상세 검증은 모두 0건이다. 사용자에게 실제 추천 또는 승인 대상을 제공하지 못했다.
- 비용·시간: 보고서상 실행 시간은 60K 약 18.6초, 200K 약 59.0초와 47.3초, 400K 약 74.5초다. 같은 통제 실험이 아니므로 효율 순위로 해석하지 않는다.
- 오프라인 시연: 모의 모델의 승인·거절·중복·변경 테스트가 통과한 사실은 실제 모델/실제 웹 결과와 분리한다.

## Phase 6 · 실제 사용자 평가 및 제출 준비

### 프로필 입력 형식

아래 형식은 입력 준비용 빈 틀이다. 실제 값을 생성하거나 예시 경력으로 채우지 않았다. `null`과 빈 배열은 “미제공/아직 확인 안 됨”을 뜻하며, 지원 조건이 없다는 뜻이 아니다.

```json
{
  "education": {
    "highest_level": null,
    "graduation_status": null,
    "expected_graduation_date": null,
    "major": null
  },
  "skills": [],
  "projects": [],
  "work_experience": [],
  "preferred_roles": [],
  "preferred_employment_types": [],
  "preferred_regions": [],
  "constraints": []
}
```

사용자가 입력한 학력·졸업 예정일·전공·기술·프로젝트·경력·선호만 넣고, 연락처·API 키·불필요한 식별 정보는 넣지 않는다. 모델·애플리케이션 로그와 공개 corpus에 원본 프로필을 복사하지 않는다.

### 평가 시나리오

| 시나리오 | 입력/관찰 | 기대 상태 |
|---|---|---|
| 프로필 일치 추천 | 사용자가 직접 제공한 사실 + 검증된 현재 JD | 필수 조건 충족 근거를 표시한 recommend, 승인은 별도 |
| 자격 미충족 | 공식 JD에서 필수 학력/경력 제한 확인 | ineligible 및 근거, 일정 제안 없음 |
| 근거 부족·출처 미확인 | 원문 누락, 게시자 연결 또는 마감 확인 불가 | unknown/hold, 추정 사실을 만들지 않음 |
| 중복 이벤트 | 같은 공고·버전·사용자 상태 재입력 | silence/duplicate 기록 |
| 공고 변경 | 등록된 일정의 중요한 마감/JD 변경 | update 제안. 기존 일정이 없으면 update 금지 |
| 승인·거절 | 같은 pending proposal에 승인 또는 거절 | 승인만 시연 캘린더 반영, 거절 기록 및 미등록 |

### 제출 및 시연 산출물

- `agent-explanation.md`는 목표 구조와 실제 실행을 분리했다. 실제 웹 결과 0건의 상세 검증을 숨기지 않는다.
- `agent-demo-script.md`는 fixture 승인 흐름과 실제 웹 로그를 별도 화면으로 나눈다. 로컬 캘린더를 운영 계정 연동으로 설명하지 않는다.
- 실제 Search Agent 사례로 질의 변경(Q1→Q2→Q3)과 출처 전환(Q5→Q6)을 기록에 근거해 소개할 수 있다. Deep Agents의 이유는 관측을 도구 선택과 다음 탐색에 반영하는 제어 흐름에 있다. 우수성 수치나 고정 corpus에 대한 일반 성능은 주장하지 않는다.
- 오프라인 모의 모델·가상 corpus·실제 Luna 고정 corpus·실제 Luna+Tavily 웹을 네 종류로 구분한다.
- 실제 400K 실험은 LangSmith에 올리지 않았고 로컬 report/audit만 남았다. trace 링크를 만들지 않는다.

## 남은 문제와 다음 작업 우선순위

1. Windows 일반 개발 터미널 또는 CI에서 `socket.socketpair()` pytest 오류를 재현해 환경 경계와 테스트 문제를 확정한다. 실패 6건은 assertion 이전에 종료돼 전체 회귀가 완전 통과한 상태가 아니다.
2. 현재 보안 기준을 유지한 채 출처 확인과 잠정 JD 추출의 상태를 분리할지 설계 결정한다. 새 도메인 화이트리스트를 늘리는 방식은 사용하지 않는다.
3. 합법적으로 접근되는 공개 공고 한 건에서 원문·직무·마감·출처 관계와 학력/경력 근거가 확보되는지 수동 검토한다. 조건이 안 되면 보류 그대로 기록한다.
4. 사용자가 실제 프로필 값을 제공한 뒤 로컬 전용 입력으로 적용하고, 모의 평가와 실제 평가를 분리한다. 현재 실험 결과에는 실제 프로필이 없다.
5. Playwright 브라우저 시연을 별도 실행해 로컬 시연 화면을 녹화한다. 기존 테스트의 모의 승인 흐름과 실제 웹 탐색 화면을 혼합하지 않는다.
6. 상세 검증이 실제로 1건 이상 완료되기 전에는 적격 추천 및 E2E 작업 완수 성공 사례를 제출 주장으로 사용하지 않는다.

## 변경 및 실행 기록

- 이 작업에서 갱신한 문서: `docs/submission/agent-explanation.md`, `docs/submission/agent-demo-script.md`, 본 보고서.
- 400K 실험 중 코드·프롬프트는 수정하지 않았다. 기존 paid-test report/audit 및 과거 실행 자료는 수정·삭제하지 않았다.
- Git status에는 이 문서 이전부터 누적된 Phase 작업이 다수 남아 있다. 이번 작업에서 commit/push는 하지 않았다.
- 유료 run은 승인된 400K 1회만 실행했다. 사용자가 추가 유료 실행 금지를 명시했으므로 뒤 문장의 “최대 5회”를 추가 실행 승인으로 해석하지 않았다.
