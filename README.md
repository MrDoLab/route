# ROUTE

ROUTE는 채용 공고를 저장하고 지원 일정과 준비 시간을 관리하는 웹앱입니다.

- 공고 URL에서 기업·직무·마감 정보를 추출하고, 이미지 공고는 OCR로 읽습니다.
- 월간 캘린더와 공고 목록에서 마감과 지원 현황을 관리합니다.
- 준비 시간, 우선순위, 가용 시간을 기준으로 지원 조합을 비교합니다.
- 로컬 Agent는 프로필에 맞는 채용 기회를 탐색하고 지원 자격과 추천 근거를 보여줍니다. 사용자가 승인한 제안만 일정에 반영합니다.

## 로컬 실행

Node.js 22.12 이상과 npm이 필요합니다. 지원 조합 비교에는 Python 3.11 이상이 필요합니다.

```powershell
npm ci
npm run dev
```

[http://127.0.0.1:3000](http://127.0.0.1:3000/)에서 엽니다. 공고는 기본적으로 브라우저에 저장됩니다. 계정 저장을 사용하려면 [웹앱 환경변수 예시](apps/frontend/.env.example)를 `apps/frontend/.env.local`로 복사하고 [Supabase 마이그레이션](infra/supabase/migrations/)을 적용합니다.

### 로컬 Agent

Python 3.12와 `uv`를 설치한 뒤, 저장소 루트에서 실행합니다.

```powershell
Push-Location services/agent
uv sync --locked
Pop-Location
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-agent-demo.ps1
```

[채용 기회 탐색](http://127.0.0.1:3000/opportunities)에서 오프라인 예시를 실행할 수 있습니다. 실제 웹 검색은 `services/agent/.env`에 아래 설정을 입력한 뒤 실행 명령에 `-Live`를 붙입니다. [Agent 환경변수 예시](services/agent/.env.example)

| 실행 환경 | 필요한 설정 |
| --- | --- |
| 로컬 웹앱·오프라인 Agent | API 키 없이 실행 가능 |
| Vercel Container | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `PORT=3000`. 프로덕션에는 `APP_ORIGIN`도 설정 |
| 로컬 Agent 실제 웹 검색 | `OPENAI_API_KEY`, `OPENAI_MODEL`, `TAVILY_API_KEY`, `AGENT_DEMO_LIVE_BUDGET_USD`의 양수 한도 |

실제 키를 담은 환경변수 파일은 Git에 올리지 않습니다.

## Vercel 배포

저장소 루트에서 Vercel 프로젝트를 연결하고 미리보기부터 확인합니다.

```powershell
npx vercel link
npm run deploy:preview
```

프로덕션 배포는 `npm run deploy:production`으로 실행합니다. 컨테이너는 ROUTE 웹앱, OCR, Python 지원 조합 비교를 실행합니다. 실제 Agent 탐색을 공개하려면 별도 Agent 서비스와 계정별 저장소 연동이 필요합니다. [Vercel 배포 안내](docs/deployment.md)

## 문서

- [시스템 구조](docs/architecture/current-system.md)
- [Agent 실행과 평가](docs/architecture/agent-workspace.md)
