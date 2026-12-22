# Session G Follow-up · Shared Runtime Recovery & Product Integration

**실행 ID:** `session-g-shared-runtime-product-integration-20261222-r02`  
**일시:** 2026-12-22 (Asia/Seoul)  
**API 비용:** OpenAI/Tavily 호출 0회; 설정 여부만 읽음.

## Phase 1 · 공통 실행 환경

### 발견 사항

- Session A/B가 Node/npm을 못 찾은 원인은 설치 누락이 아니라 현재 PowerShell의 `PATH`였다. `Get-Command node/npm`은 없었지만 저장소의 `scripts/activate-dev.ps1`은 다음 기존 설치를 PATH에 넣는다.
  - Node `v22.22.0`, npm `10.9.4`
  - uv `0.13.17`, Python `3.12.16`
- Frontend 의존성은 workspace 루트 `node_modules`에 설치되어 있었다. `apps/frontend/node_modules/next` 별도 디렉터리는 없지만 `apps/frontend`에서 Next 16.4.6을 실행할 수 있다.
- `services/agent/.venv/Scripts/python.exe`가 있었고 Python 패키지는 이미 동기화돼 있었다.
- 기본 Next.js dev 출력 디렉터리 `apps/frontend/.next/dev`는 포트별로 분리되지 않아 `next dev`를 다른 포트로 시작해도 같은 dev lock을 확인했다. 첫 시도는 lock이 가리킨 PID 6868/3017 프로세스 정보와 충돌했다. 이후 PID 6868은 더 이상 실행 중이지 않았다. 다음 시작 시 lock 메시지는 PID 28600/13100을 보고했다. 3017이나 다른 세션 프로세스는 종료하지 않았다.
- 기존 `.next`와 dev 빌드 자료는 보존했다. Next 문서의 `distDir` 안내에 따라 격리 포트 실행에만 `.next-agent-<FrontendPort>`를 지정하도록 구성했다. Next가 `tsconfig.json`에 해당 distDir의 generated types 경로를 추가했다.

### 복구 및 smoke test

기존 `scripts/start-agent-demo.ps1`과 `scripts/activate-dev.ps1`을 재사용해 다음 격리 인스턴스를 기동했다.

| 구성 | 실행값 |
| --- | --- |
| Frontend / Agent Demo URL | `http://127.0.0.1:3100/agent-demo` |
| Next.js home | `http://127.0.0.1:3100/` |
| FastAPI health | `http://127.0.0.1:8100/health` |
| Next Agent API proxy | `http://127.0.0.1:3100/api/agent-demo` |
| Capture Gateway | `http://127.0.0.1:3100/api/agent-demo/search-source` |
| Next dev output | `apps/frontend/.next-agent-3100/` |
| Agent state DB | `services/agent/.agent-state/session-g-shared-runtime-20261222-r01.sqlite3` |

`/`, `/agent-demo`, FastAPI `/health`, Next→Agent `/api/agent-demo`가 HTTP 200을 반환했다. Agent→Next Capture Gateway에 저장된 local gateway token으로 테스트용 요청을 보냈다. Gateway가 응답했고 loopback 목적지는 캡처하지 않고 `source_failure`로 막혔다. 공개 URL 조회는 하지 않았다.

기존 사용자 입력 화면의 `내 지원 프로필`과 같은 Next proxy `POST /api/agent-demo` (`action=profile`)로 격리 세션에 테스트 프로필을 저장하고 `?view=profile`에서 다시 읽었다. `queued=0`이었다. SQLite를 직접 수정하지 않았다. 확인용 profile은 Demo session에만 있었고 Supabase 사용자 profile이 아니다.

OpenAI 및 Tavily 설정은 양쪽 모두 사용 가능으로 확인했지만 호출하지 않았다. token 값은 화면, 명령 출력, 문서에 기록하지 않았다. 기본 실행 스크립트는 기존 `.agent-state/local-gateway.token` 파일을 만들거나 재사용한다.

### A/B/C 실행 안내

저장소 루트에서 다음을 실행한다. 활성화 스크립트가 Node/npm, uv, Python 경로를 현재 PowerShell에 적용한다.

```powershell
& .\scripts\activate-dev.ps1
$env:AGENT_STATE_PATH = Join-Path (Get-Location) 'services/agent/.agent-state/session-a.sqlite3'
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-agent-demo.ps1 -AgentPort 8101 -FrontendPort 3101
```

각 세션은 다른 `AGENT_STATE_PATH`, Agent port, Frontend port를 사용한다. 비기본 Frontend port는 자동으로 `.next-agent-<port>`를 사용해 `.next` dev lock/cache를 공유하지 않는다. 스크립트가 `ROUTE_AGENT_DEMO_TOKEN`, `ROUTE_AGENT_DEMO_PORT`, `APP_ORIGIN`, `ROUTE_SEARCH_FETCH_PORT`를 프로세스에 설정하고 종료 시 원래 shell 값을 복원한다. 예를 들어 A는 8101/3101, B는 8102/3102, C는 8103/3103을 사용할 수 있다. 세션별 Chrome/Edge profile 또는 새 private context를 사용하면 HMAC session cookie도 분리된다.

UI에서 `/agent-demo` → **내 지원 프로필**을 열어 입력하고 **프로필 저장**을 누른다. 이 profile은 Demo SQLite session에 저장된다. `.env`의 OpenAI/Tavily 변수 이름은 `OPENAI_API_KEY`, `TAVILY_API_KEY`이며 본 실험에서 호출하지 않았다.

## Phase 2 · ROUTE localStorage 통합

### 저장 경로 및 선택

기존 공고 저장 모델은 `JobDraft`이고 Dashboard `useJobStorage()`가 익명 사용자를 `LocalJobRepository`에 연결한다. `LocalJobRepository.save()`가 draft 검증, 중복 URL 검증, localStorage 저장을 담당한다. 기존 Dashboard는 저장소를 재조회해 Calendar와 Optimizer input을 만든다.

최소 통합은 Agent 승인 뒤 사용자가 추가로 **기존 ROUTE 공고로 가져오기**를 누르는 방식으로 구현했다. Agent approval과 ROUTE 저장은 별도 작업이다. 가져오기 실패 시 화면에 ROUTE 저장 실패로 표시하고, Agent 승인 상태는 그대로 남는다. 화면은 Agent demo 캘린더를 제품 캘린더라고 부르지 않는다.

가져오기는 현재 조건을 모두 만족할 때만 나타난다.

- proposal status `completed`
- action `recommend` 또는 `update`
- source status `confirmed`
- verification status `verified`
- 개인화 결과에 eligible role 존재
- 현재 Supabase public configuration 미설정

fixture/unverified/hold는 localStorage에 저장할 수 없다. Supabase가 설정된 경우에도 Session G는 계정 검증/저장 경로를 임의로 만들지 않고 가져오기를 비활성화한다. 이 구현은 비로그인 localStorage 경로에 한정된다.

`importApprovedAgentProposal()`은 proposal draft를 기존 `validateDraft()`에 통과시키고 기존 `LocalJobRepository.save()`로 저장한다. proposal → ROUTE job 연결은 같은 브라우저 localStorage의 `route:agent-proposal-links:v1`에 `{proposalId, jobId, sourceUrl, action, linkedAt}`로 남긴다.

동일 proposal 재요청은 기존 연결과 job을 반환한다. 동일 URL·동일 내용의 별도 recommendation은 기존 job에 연결하며 새 job을 만들지 않는다. 같은 URL에 다른 내용의 recommendation은 덮어쓰지 않고 중단한다. 명시 승인된 update만 같은 URL·회사·직무를 가진 기존 ROUTE job의 deadline 등 draft 값을 갱신한다. mapping parse 실패는 기존 Job 저장 전에 중단하고, 저장 후 mapping write 실패는 두 결과를 분리해 알린다.

### 격리 browser 흐름

Playwright 전용 브라우저 storage와 Session G SQLite로 승인·가져오기 흐름을 검증했다.

1. Scripted Agent가 fixture `phase2_08` (`phase2_bachelor` profile)을 `recommend`로 평가하고 proposal을 생성.
2. 사용자 승인으로 Agent demo SQLite calendar에 승인 완료.
3. E2E에서만 Agent response의 source status를 `confirmed`로 stub해 검증 완료 contract의 제품 저장 경로를 통과. 테스트 draft deadline은 Calendar UI 검증을 위해 현재 날짜 근처로 stub.
4. 사용자가 별도 가져오기 버튼을 눌러 ROUTE localStorage에 `Job` 저장.
5. `/` 재접속 후 existing Dashboard Calendar와 모든 공고 목록에 표시.
6. 지원 조합 비교 화면의 Optimizer candidate selection 목록에서 동일 공고 확인.
7. browser reload 후 Job 및 proposal↔job mapping 유지 확인.

이 브라우저 테스트의 source confirmation은 **실제 publisher 검증 결과가 아니다**. 실제 Agent fixture는 `source_status=fixture`로 남으며 같은 E2E에서 가져오기 버튼이 숨겨지는 것을 확인했다. Positive 저장 E2E는 이미 확인된 상태를 가정하는 client response contract stub이며, 실제 웹/유료 모델 결과를 증명하지 않는다.

Agent와 ROUTE ID는 UUID 네임스페이스가 다르다. E2E 및 단위 테스트가 `route:agent-proposal-links:v1`의 proposal UUID → `Job.id` 연결을 검사한다. 이 경로에서 Agent calendar ID는 기존 ROUTE calendar ID로 변환하지 않는다. Dashboard Calendar는 저장된 `Job.deadlineDate`를 표시하며 Optimizer는 그 `Job` 목록을 입력으로 받는다.

### Supabase 범위

이번 환경의 Supabase URL/key는 비어 있었다. Supabase 로그인 계정, RLS, 사용자 소유권 검증은 하지 않았다. Supabase 사용자에게 Agent proposal을 쓰거나 Agent session UUID를 사용자 ID로 바꾸는 동작은 추가하지 않았다.

## 변경 파일

- `apps/frontend/next.config.ts`: Demo port별 개발 출력 분리.
- `scripts/start-agent-demo.ps1`: 격리 Next distDir 설정/복구.
- `.gitignore`: 포트별 generated distDir 제외.
- `apps/frontend/src/lib/agent-import.ts`: 승인·검증 gate, 기존 LocalJobRepository 저장, 중복 처리, ID mapping.
- `apps/frontend/src/components/agent-demo.tsx`: 명시 가져오기 버튼, 결과 구분, Demo 캘린더 명칭 정정.
- `apps/frontend/src/app/agent-demo/page.tsx`: Supabase 설정 시 local-only 가져오기 비활성화.
- `apps/frontend/tests/agent-import.test.ts`: trust gate, 저장, 중복, update, 기존 데이터 보존, mapping 실패 테스트.
- `apps/frontend/tests/e2e/agent-demo.spec.ts`: fixture 차단 및 승인→가져오기→Dashboard/Calendar/Optimizer/reload E2E.
- `docs/submission/agent-demo-script.md`, `agent-explanation.md`: localStorage 가져오기 범위와 fixture 차단을 시연/설명 문서에 반영.
- `apps/frontend/tsconfig.json`: Next dev가 `.next-agent-3100` generated types include를 자동 추가.

## 테스트 결과 및 제한

- Frontend Vitest: **452 passed, 1 skipped**.
- TypeScript typecheck: 통과.
- Agent demo 회귀: **6 passed**.
- Python Optimizer 회귀: **23 passed**.
- Playwright fixture/scripted Demo E2E: **6 passed** 실행을 확인. 제품 가져오기 테스트는 격리 브라우저 localStorage, source contract stub 사용.
- E2E를 다시 단독 실행한 한 번은 90초 timeout 및 Playwright trace 파일 `ENOENT`로 종료됐다. shared `test-results`/trace output 경합 가능성이 있으나 원인을 확정하지 못했으므로 해당 재시도는 통과로 계산하지 않았다.
- 공개 URL/실제 모델/실제 웹 E2E: 미실행. OpenAI/Tavily 호출 0.

## 남은 통합 범위

이 변경은 Agent state DB를 ROUTE 저장소로 옮기지 않는다. 로그인/Supabase 사용자 통합은 인증·RLS·테스트 계정 없이 미지원이다. 실제 source-confirmed 공고에서 Agent → route product import는 이번 fixture 결과로 실증하지 않았다. `source_status=confirmed` 결과를 얻는 세션 A/B/C 실험이 별도 필요하다. 현재 검증된 것은 trusted contract를 만족하는 제안의 명시적 localStorage 가져오기와 기존 ROUTE 화면 연결, 그리고 fixture 차단이다.
