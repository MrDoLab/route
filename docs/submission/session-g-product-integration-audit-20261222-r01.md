# Session G · Product Integration & Data Integrity Audit

**실행 ID:** `session-g-product-20261222-r01`  
**실행일:** 2026-12-22 (Asia/Seoul)  
**범위:** 제품 컴포넌트 간 데이터 연결, 저장 경계, 승인 후 ROUTE 화면 반영 여부. Agent 판단 품질은 평가하지 않음.

## 요약

현재 Agent Demo는 기존 ROUTE 제품 저장소에 통합되지 않았다. `/agent-demo`는 브라우저에서 Next.js `/api/agent-demo` 게이트웨이를 거쳐 FastAPI `/demo/*`에 연결되고, 세션별 데이터는 `AGENT_STATE_PATH` SQLite 파일의 scope에 저장된다. 승인된 일정은 Demo 페이지에 표시되지만 기존 대시보드와 캘린더가 사용하는 저장소로 복사되지 않는다.

기존 대시보드는 비로그인 상태에서 `localStorage`의 `deadline-note:jobs:v1`을, 로그인 상태에서 Supabase `public.jobs`를 사용한다. Agent API는 이 저장소에 쓰지 않는다. 따라서 “Agent Demo에서 승인된 일정이 기존 ROUTE 대시보드·캘린더에 반영된다”는 제품 통합은 **미구현**이다. 이 연결을 증명하지 않는 한 Demo 캘린더를 ROUTE 운영 캘린더로 설명하면 안 된다.

## 실행 구조 및 구성

| 구성요소 | 현재 연결 및 저장 위치 |
| --- | --- |
| Next.js Frontend | `apps/frontend`; 기존 실행 스크립트 기본 포트 `127.0.0.1:3000`. `/agent-demo`는 Demo 화면이며 기존 Dashboard는 `/`이다. |
| Next.js API Routes | `/api/agent-demo`가 요청 출처 검사 후 loopback FastAPI에 프록시한다. `ROUTE_AGENT_DEMO_PORT` 기본 `8000`, `ROUTE_AGENT_DEMO_TOKEN`으로 토큰을 전달한다. HMAC 서명 HttpOnly 세션 쿠키에서 Demo session UUID를 유지한다. `/api/agent-demo/search-source`는 공개 URL 캡처를 처리한다. |
| 연결 환경변수 | Next 게이트웨이: `ROUTE_AGENT_DEMO_PORT`, `ROUTE_AGENT_DEMO_TOKEN`, `APP_ORIGIN`, `ROUTE_SEARCH_FETCH_PORT`. FastAPI: `AGENT_STATE_PATH`, `ROUTE_AGENT_DEMO_TOKEN`, `ROUTE_SEARCH_FETCH_PORT`, 선택적인 `OPENAI_API_KEY`, `TAVILY_API_KEY`. 기존 Supabase: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`; 검사한 값은 비어 있었다. |
| FastAPI Agent | `services/agent`; 기존 스크립트 기본 `127.0.0.1:8000`. 기본 시연은 `tests/run_demo.py`의 scripted model을 사용한다. `-Live`는 유료 모델/검색 설정을 요구하지만 본 실행에서는 사용하지 않았다. |
| Agent state SQLite | `AGENT_STATE_PATH` 지정 파일. `runs`, `workspace_postings`, `workspace_documents`, `workspace_profiles`, `approvals`, `calendar` 등 scope가 분리된 시연 데이터. 승인 및 캘린더 저장은 여기서 완료된다. |
| 기존 ROUTE 저장소 | 익명 브라우저는 `localStorage` (`deadline-note:jobs:v1`), 로그인은 Supabase `public.jobs` + RLS/RPC. 현재 Agent 승인 경로에서 둘 중 어느 곳에도 요청하지 않는다. 검사 당시 `apps/frontend/.env.local`의 Supabase URL/key는 빈 값이었다. |
| 기존 Dashboard/Calendar | `Dashboard`가 `useJobStorage()` 결과를 사용한다. Agent Demo는 별도 `/agent-demo` 페이지 내에서 자체 `Calendar`에 `DemoView.jobs`를 전달한다. |
| Python Optimizer | 별도 서버가 아니다. 기존 Next.js `/api/optimize`가 `services/optimizer/optimizer.py`를 자식 프로세스로 실행한다. 입력은 기존 ROUTE `Job` 목록이며 Agent SQLite는 읽지 않는다. |

기본 실행 포트 외에 격리 실행은 Agent `8100`, Frontend `3100`을 사용하도록 기존 `scripts/start-agent-demo.ps1`을 호출했다. `AGENT_STATE_PATH`는 새 `.agent-state/session-g-product-20261222-r01.sqlite3`로 지정했다. Agent는 시작했으나 Next.js 실행 시 기존 `next dev`가 포트 `3017`에서 이미 동작 중이라는 충돌을 반환했다. 해당 프로세스는 다른 병렬 작업의 것으로 보고 중지하거나 재사용하지 않았다. 따라서 브라우저 E2E는 실행하지 않았다.

## 추적한 데이터 흐름

모의 fixture `phase2_08` 및 fixture profile `phase2_bachelor`를 사용해 FastAPI TestClient에서 한 건을 진행했다. 실제 URL 수집, OpenAI, Tavily 호출은 없었다.

| 필드 | 실행 결과 |
| --- | --- |
| user ID | `phase2_bachelor` |
| job ID | `phase2_08` |
| 원문 출처 | `services/agent/fixtures/documents/phase2_08_jd.md`; fixture 공고 `https://jobs.example.test/phase2_08` |
| assessment ID | `17854e45-9330-447c-b2bb-e31fb9864245` |
| proposal ID | `17854e45-9330-447c-b2bb-e31fb9864245` (현재 proposal은 assessment run ID를 사용) |
| calendar ID | `13e29797-b617-40f7-9c98-eb736291c77a` |
| 승인 상태 | `completed`; 재요청도 같은 완료 응답 (idempotent) |
| 저장 위치 | 격리 SQLite의 `demo:<session UUID>` scope. calendar row 1개, 마감 `2099-03-31` |
| 기존 ROUTE 화면 반영 | 미반영. Demo 자체 캘린더만 상태 endpoint에서 다시 읽음. 기존 `/` 화면 저장소에는 write/read 연결 없음 |

프로필·공고·검증·Personal 평가·Manager 결정·승인 proposal·Demo 일정 생성은 Demo API에서 이어졌다. 다만 검색/캡처에서 만든 posting의 ID는 `local_<uuid>` 계열이며 기존 Supabase job UUID와 매핑되지 않는다. 이번 fixture 흐름은 파일 fixture를 사용하므로 posting 저장 API의 `workspace_postings`에 새 공고를 삽입하는 웹 사용자 흐름과는 별도다. 실제 캡처/가져오기 기능도 Demo SQLite workspace에 저장된다.

## 일관성 및 실패 검증 현황

| 항목 | 결과 |
| --- | --- |
| 동일 승인 반복 | 통과. 완료 결과와 calendar ID 유지 |
| 동일 공고 반복 이벤트 | `DUPLICATE_EVENT` 및 기존 proposal/calendar 보존을 회귀 테스트로 확인 |
| 기존 일정 마감 변경 | 회귀 테스트에서 동일 calendar ID 갱신 확인 |
| 세션 격리 | 다른 세션에서 run/proposal 조회·승인 불가 확인 |
| 서버 재생성 | 회귀 테스트에서 새 앱 인스턴스가 같은 SQLite의 calendar/proposal을 읽는 경로 확인 |
| 새로고침/페이지 이동 | Demo 상태 polling 및 cookie/session 구현을 확인. 브라우저 E2E는 포트 충돌로 실행하지 못함 |
| Agent 연결 실패 / timeout / 부분 평가 | API/오류 분류 코드 확인. HTTP 장애를 실제 주입한 E2E는 미실행 |
| Capture 게이트웨이 실패 | 실패 시 capture 응답 오류를 posting warning으로 저장하는 코드 경로 확인. 네트워크 오류 주입 미실행 |
| 일정 등록 실패 | 회귀 테스트에서 기존 일정 없는 update가 failed로 끝나고 일정 생성하지 않는 경우 확인 |
| Optimizer가 Agent 등록 job 사용 | 미연결. optimizer 입력은 기존 Dashboard `Job` 모델에서만 생성되며 Agent calendar를 조회하지 않음 |

## 비교 조건 및 정량 결과

- **실행 A (목표된 제품 경로):** 격리 frontend + Agent 실행. Agent는 기동했지만 기존 Next dev 충돌(`3017` 이미 사용 중)로 새 frontend 기동이 중단되어 브라우저 E2E까지 가지 못함.
- **실행 B (격리 API):** 동일 fixture/scripted model을 TestClient에서 실행. 프로필→평가→proposal→승인→Demo calendar 저장, 반복 승인 재실행.
- **회귀 검증:** `services/agent/tests/test_demo.py` 6 passed; Frontend Vitest 441 passed / 1 skipped; Frontend typecheck 통과; Python optimizer 테스트 23 passed.
- **API/비용:** 외부 유료 API 0회, OpenAI token 0, Tavily 요청 0, 추정 비용 USD 0. 모델 응답은 로컬 scripted model.

## 연결되지 않은 부분과 P0

**P0 통합 문제:** Agent 승인 후 실제 ROUTE Dashboard/Calendar에 일정이 나타나지 않는다. 현재 사용자에게 보이는 Demo 일정은 FastAPI SQLite `calendar` 테이블의 행이며 제품의 사용자 소유 일정이 아니다. 로그인한 Supabase 사용자와 Agent session UUID도 연결되지 않는다. 프로필 저장 역시 Demo session profile이며 실제 사용자 프로필은 읽지 않는다.

최소 개선 후보는 별도 승인형 통합 계약을 정하는 것이다: 인증된 ROUTE user ID 전달/검증, 기존 `JobDraft` 검증을 재사용, 승인 시 기존 `JobRepository`/RLS 정책으로 저장, 성공 후 기존 Dashboard를 재조회하고, Agent proposal ID와 ROUTE job/calendar ID를 멱등하게 연결한다. 구현 전에는 기존 DB 스키마 및 동일 URL·마감 수정 동작과의 매핑을 정해야 한다. 이 감사에서는 다른 세션의 판단 로직이나 제품 코드를 수정하지 않았다.

## 변경 파일과 회귀 결과

이번 세션에서 추가한 파일은 이 실행 보고서뿐이다. 기존 미커밋 변경은 보존했다. 코드 수정은 하지 않았다.

- `services/agent/tests/test_demo.py`: 6 passed (승인·중복·변경·세션 격리·SQLite 재생성 관련 경로 포함)
- `apps/frontend` Vitest: 441 passed, 1 skipped
- `apps/frontend` TypeScript typecheck: 통과
- `services/optimizer/test_optimizer.py`: 23 passed
- Browser E2E: 미실행. 별도 Next dev 시작이 기존 3017 프로세스와 충돌했으며 타 세션 프로세스를 건드리지 않음.

## 남은 문제 / 통합 주의사항

1. Demo session은 인증된 사용자 ID가 아니므로 운영 사용자 상태로 승격하면 안 된다.
2. Agent calendar ID와 기존 ROUTE job ID는 별도 네임스페이스이며 현재 매핑 테이블/API가 없다.
3. `local_*` candidate ID를 Supabase UUID로 직접 재사용할 수 없다.
4. Session G browser-level 새로고침·Next/Agent 장애 주입은 포트 충돌로 미검증이다. 현재 API 테스트 통과를 브라우저 연결 보증으로 확대 해석하지 말 것.
5. 로그인/Supabase 통합 실험은 테스트 계정과 별도 DB 정책 확인 전 수행하지 않았다. 검사한 `.env.local`에는 Supabase 설정값이 없었다.
