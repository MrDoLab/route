# Vercel 배포

기존 공개 주소는 [ROUTE](https://route-rsj0402-6579.vercel.app)입니다. 저장소 루트의 `Dockerfile.vercel`로 Next.js, Python 지원 조합 비교, 한국어·영어 OCR을 한 컨테이너에서 실행합니다. 기존 프로젝트를 사용하거나 새 Vercel 프로젝트를 연결할 수 있습니다.

공개 배포에는 홈, 지원 캘린더, 공고 관리·분석, 지원 조합 비교, 설정과 Supabase 계정 저장이 포함됩니다. 채용 기회 탐색·검토·Agent 프로필·실행 기록은 현재 로컬 Agent 서비스에 연결되어 있습니다. 해당 기능을 공개 배포하려면 별도로 실행되는 Agent 서비스와 계정별 영속 저장소 연동이 필요합니다.

## 프로젝트 설정

1. Vercel의 **Root Directory**를 저장소 루트로 두고 **Framework Preset**을 **Container**로 설정합니다. 기존 프로젝트도 이 두 값을 확인합니다. 컨테이너의 설치·빌드는 Dockerfile에서 실행합니다.
2. Supabase에 [마이그레이션](../infra/supabase/migrations/)을 적용한 뒤 아래 환경변수를 설정합니다. Preview와 Production에는 각 환경에서 사용할 Supabase 프로젝트 값을 지정합니다.

| 변수 | 값 |
| --- | --- |
| `NEXT_PUBLIC_SUPABASE_URL` | Supabase 프로젝트의 HTTPS 주소 |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Supabase publishable 키 또는 기존 공개 anon 키 |
| `PORT` | `3000` |
| `APP_ORIGIN` | Production에만 고정 도메인의 `https://…` 주소 설정, 경로 없이 입력 |

`PORT`와 Supabase 변수는 Preview와 Production 모두에 등록합니다. Preview의 `APP_ORIGIN`을 비워 두고 Vercel의 시스템 환경변수 제공을 활성화하면 앱이 `VERCEL_URL`과 `VERCEL_PROJECT_PRODUCTION_URL`에서 배포 주소를 확인합니다. Supabase 설정은 컨테이너 실행 시 읽습니다. 로컬 Agent용 `ROUTE_AGENT_DEMO_TOKEN`, `ROUTE_AGENT_DEMO_PORT`, OpenAI·Tavily 키는 로컬 Agent 설정에서 사용합니다.

## 배포 명령

저장소 루트에서 프로젝트를 한 번 연결합니다. 기존 서비스를 갱신할 때는 같은 팀의 기존 프로젝트를 선택합니다.

```powershell
npx vercel login
npx vercel link
```

```powershell
npm run deploy:preview
npm run deploy:production
```

두 명령은 각각 `vercel deploy`와 `vercel deploy --prod`를 실행합니다. Preview를 확인한 뒤 Production 명령을 별도로 실행합니다. 새 프로젝트의 첫 CLI 배포는 Vercel에서 Production으로 배정되므로 첫 실행 전에 Production 환경변수를 등록합니다. Git 연동을 선택하면 프로덕션 브랜치에 반영할 때 Production, 다른 브랜치에서 Preview가 빌드됩니다.

CLI 업로드와 컨테이너 빌드에서 로컬 환경변수 파일, Agent 데이터, 의존성·빌드 캐시를 제외합니다.

## Supabase 인증 주소

Supabase → Authentication → URL Configuration에서 설정합니다.

- **Site URL**: 프로덕션 사이트의 `https://…` 주소
- **Redirect URLs**: `https://…/auth/callback`
- Preview에서 이메일 인증을 시험하려면 해당 Preview의 `/auth/callback`도 추가

로컬 개발을 계속한다면 기존 `http://127.0.0.1:3000/auth/callback`도 유지합니다.

## 배포 후 확인

- 로그인과 저장된 공고 조회, 수정·삭제
- 실제 URL 분석과 이미지 공고 OCR
- 공고 선택 후 Python 지원 조합 비교
- 모바일 캘린더와 이메일 확인 후 복귀

컨테이너는 Linux에서 의존성과 OCR 모델을 다시 설치합니다. Docker가 설치된 환경에서는 `docker build -f Dockerfile.vercel -t route .`로 이미지 빌드를 확인할 수 있습니다.

Hobby는 무료 사용량 범위에서 운영합니다. OCR은 CPU 사용량에 영향을 주므로 Vercel Usage에서 확인합니다. Container Runtime은 베타입니다.

공식 문서: [Container Runtime](https://vercel.com/docs/functions/runtimes/container), [Hobby 요금제](https://vercel.com/docs/plans/hobby), [무료 사용량](https://vercel.com/pricing).
