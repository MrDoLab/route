# Session I Follow-up · Integration Readiness & Safe Checkpoint

**실행 ID:** `session-i-integration-readiness-20261222-r02`  
**일시:** 2026-12-22 (Asia/Seoul)  
**범위:** 제출 후보 분류, 민감 상태 제외, 격리 검증 환경 및 복구 체크포인트 준비. 전체 회귀/최종 통합은 실행하지 않음.  
**API 호출:** OpenAI/Tavily 0회.

## Phase 1 · 제출 대상 분류

현재 snapshot은 tracked 수정 12개, untracked 166개다. 정확한 경로별 include 후보와 exclude 목록은 [Session I 파일 manifest](session-i-checkpoint-manifest-20261222-r01.txt)에 있다. manifest는 후보 목록이며 세션 소유자 완료 확인 전에는 커밋 목록으로 확정하지 않는다.

| 분류 | 후보 수 | 처리 |
|---|---:|---|
| 제품 소스 및 설정 | 62 | 검토 후보. Frontend/Agent source, 실행 스크립트 및 설정 포함 |
| 테스트 코드 | 19 | 검토 후보. Frontend, Agent 및 E2E |
| 비개인 fixture/evaluation 데이터 | 38 | 공개 corpus 및 합성 fixture로 명시된 파일 검토 후보 |
| 프로젝트 문서/실험 보고서 | 30 | 보고서별 조건과 실행 종류를 확인하고 제출 후보로 유지 |
| Demo evidence 이미지 | 22 | Session F follow-up 보고서는 격리 브라우저와 가상 fixture를 사용했다고 명시 |
| 기타 | 0 | 없음 |

제품 변경 묶음은 Session G r02의 Agent demo/ROUTE localStorage importer, Session H의 관측 UX, Session F 후속 UI와 가져오기 E2E, 그리고 담당 보고서와 연결되지 않은 extraction/safe-fetch 변경이다. Agent backend 및 평가 코드는 신규 untracked 파일이다. Session D/G/H/F 보고서에는 과거 실행 결과가 있지만 이 숫자를 이번 최종 통합 결과로 합산하지 않는다.

코드 정리 완료 여부는 저장소 자료만으로 전 세션을 확정할 수 없다. Session F 후속 보고서는 격리 UI/E2E 결과를 기록했고, Session C는 실제 저장 사용자 프로필을 Personal 평가 입력으로 재사용한 별도 자료를 추가했다. C1 및 다른 작업자의 완료 메시지를 확인하기 전까지 최종 회귀 gate는 닫힌 상태다.

## Phase 2 · 상태 파일 및 비밀정보

- `.gitignore`를 바꿔 `**/.agent-state/`가 중첩 경로까지 적용되게 했다. `git check-ignore -v`로 다음 두 경로의 ignore를 확인했다.
  - `services/agent/.agent-state/local-gateway.token`
  - `services/agent/services/agent/.agent-state/session-g-product-20261222-r01.sqlite3`
- 중복 경로 SQLite는 파일 크기나 내용을 다시 읽거나 이동/삭제하지 않았다. 체크포인트 ZIP에도 들어 있지 않다.
- `.env*` 규칙(단 `.env.example` 제외), state DB, browser/test output, build/cache와 Python 환경은 로컬 전용이다. `git status`에서 실제 `.env` 및 정상 경로 token은 나타나지 않았다. 값은 출력하거나 체크포인트에 담지 않았다.
- Session C 파일명과 계획 문서는 **실제 저장 사용자 프로필**을 재사용한다고 명시한다. 다음 여섯 파일은 개인 정보 가능성이 있어 제출/체크포인트 후보에서 제외했다.
  - `services/agent/evaluation/c3-personal-real-model-inputs-20261222-r01.json`
  - `services/agent/evaluation/c3-personal-real-model-plan-20261222-r01.md`
  - `services/agent/evaluation/session-c-real-model-plan-20261222-r01.json`
  - `services/agent/evaluation/session-c-verification-personal-20261222-r01.json`
  - `services/agent/evaluation/session-c-real-model-evaluation-20261222-r02.md`
  - `services/agent/evaluation/c3-personal-real-model-evaluation-20261222-r01.md`
- 제출 후보 텍스트의 제한된 credential 패턴 점검에서 OpenAI/Tavily/Bearer 형태의 값은 찾지 못했다. 이메일 형태는 두 테스트 파일의 `example.com` 샘플 주소에서만 나왔다. 이 검사는 키 보안 검토를 대신하지 않는다.

## Phase 3 · 실행 산출물 격리

Next 16.4.6 로컬 문서(`next/dist/docs`)를 확인했다. `next-env.d.ts`는 Next가 관리하며 수동 편집하지 말고 ignore하는 generated file이다. `next typegen`은 현재 config의 `distDir` 아래 route types와 `next-env.d.ts`를 생성한다. 현재 generated 파일은 `.next-agent-3018`을 참조하지만 `tsconfig.json` include는 3100/3207이다. 파일이 서버에 의해 갱신 중일 수 있어 이번 단계에서는 덮어쓰거나 수동 수정하지 않았다.

최종 단일 실행 환경은 Frontend `127.0.0.1:3300`, Agent `127.0.0.1:8300`, Next distDir `.next-agent-3300`, Agent state `services/agent/.agent-state/session-i-final.sqlite3`로 정한다. Session D/G/H/F에서 확인된 3000/3010/3018/3100/3207과 분리된다. 마지막 포트 점검 시 3300/8300은 listener가 없었고 3100/8100은 기존 listener가 남아 있었다. 기존 프로세스는 종료하지 않는다.

코드 freeze 후 생성 순서는 다음과 같다.

1. 현재 다른 Next 서버가 종료된 것을 확인한다.
2. 저장소 루트에서 `scripts/activate-dev.ps1`을 실행하고 `AGENT_STATE_PATH`를 위의 새 ignore DB로 지정한다.
3. `scripts/start-agent-demo.ps1 -AgentPort 8300 -FrontendPort 3300`으로 demo/API와 격리 Next dev를 올린다. 스크립트가 `.next-agent-3300`을 선택한다. 최초 기동 시 Next가 generated types와 `tsconfig.json` 경로를 갱신하는지 확인한다.
4. E2E 종료 후 이 서버를 정상 종료한다. 이후 build도 같은 전용 distDir를 사용하며 dev/build를 동시에 실행하지 않는다.

Playwright CLI가 `--output` override를 지원함을 설치본 코드에서 확인했다. 최종 명령은 workspace 실행 기준 `--output test-results/session-i-final-r01`을 사용한다. 이 경로는 기존 ignore된 `test-results/` 아래다. 일부 기존 spec은 별도로 `test-results/*.png`에 캡처하므로 최종 전용 E2E만 순차 실행한다.

## Phase 4 · 안전 체크포인트 및 include/exclude

Local recovery snapshot을 TEMP에 만들었다. Git index를 바꾸거나 원격 저장소에 push하지 않았다.

- 디렉터리: `C:\Users\do713\AppData\Local\Temp\ROUTE-session-i-readiness-20261222-160234`
- `tracked-working-diff.patch`: tracked 변경의 binary diff
- `untracked-review-candidates.zip`: untracked 후보 160개, state와 6개 개인 평가 자료 제외
- `git-status.txt`: snapshot 시점 상태
- ZIP entry 검사: private DB/개인 평가 파일 0개

이 복사본은 복구용 snapshot이며 제출 archive가 아니다. 세션이 계속 수정하는 파일은 현재 워크트리에 그대로 두었다.

최종 포함 후보는 manifest의 전체 경로 목록이다. 핵심 제외 대상은 generated `apps/frontend/next-env.d.ts`, 중복 경로 SQLite, Session C 개인자료 6개, `.env`, `.agent-state`, `.next*`, `node_modules`, Python 환경, test/build/cache 산출물이다. generated `next-env.d.ts`는 현재 파일을 건드리지 않고, 모든 세션이 멈춘 뒤 전용 distDir로 재생성한 후 커밋에서 제외한다.

## Phase 5 · 전체 회귀 실행 준비

이번 실행에서는 테스트·전체 build·Playwright를 실행하지 않았다. 마지막 관찰 시 `:3100` 및 `:8100` listener가 남았고, 15:57 이후 `test-results`에 기존 run 기록이 있었다. 전 세션 완료 여부도 확정되지 않았다.

freeze 이후 권장 순서:

1. 담당 세션의 완료 보고 및 변경 파일 manifest 대조. untracked Agent/C1 및 F 변경을 포함해 담당자별 승인/완료 상태 확인.
2. `.agent-state/session-i-final.sqlite3`와 pytest basetemp를 새 경로로 분리하고 `uv run --locked --offline --group dev python -m pytest -q --basetemp .agent-state/session-i-pytest-tmp`를 `services/agent/`에서 실행.
3. `npm run test --workspace @route/frontend` 실행.
4. 최종 Next dev를 한 개만 올려 generated types를 만든 뒤 `npm run typecheck --workspace @route/frontend` 실행.
5. `npm run test:python`으로 Python Optimizer 테스트 실행.
6. 동일한 단일 Next/Agent 환경을 대상으로 `ROUTE_AGENT_MVP_E2E=1`, `PLAYWRIGHT_BASE_URL=http://127.0.0.1:3300`을 설정해 `npm run test:e2e --workspace @route/frontend -- --output test-results/session-i-final-r01` 실행.
7. Next/Agent를 정상 종료하고 `ROUTE_NEXT_DIST_DIR=.next-agent-3300`에서 `npm run build --workspace @route/frontend` 실행.
8. 결과를 새 통합 실행 ID로 기록. 제품 오류, 환경/Windows socket 권한, test output 경합, fixture 기대값을 별도 분류.

Agent suite는 pytest의 기본 marker 설정으로 `live`를 제외한다. 테스트 전용 Agent state를 지정해 기존 DB를 공유하지 않는다. OpenAI/Tavily live 실험은 실행하지 않는다.

## 현재 판단

Phase 1–4의 비간섭 준비는 완료했다. `.gitignore`와 readiness/manifest 문서 외 제품 코드는 수정하지 않았다. 현재 안전 복구 snapshot은 마련됐지만, 세션 완료 확인과 isolated final run이 남아 있어 최종 통합 완료 상태는 아니다.
