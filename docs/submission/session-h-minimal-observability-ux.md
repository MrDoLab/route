# Session H 후속 · Minimal Observability UX 개선

검토/수정일: 2026-12-22

## 변경

수정 파일은 기존 시연 화면 두 곳이다.

- `apps/frontend/src/components/agent-search.tsx`: API `stage`를 화면에 표시한다. `collection`은 “후보 수집”, `verification`은 “저장 후보 검증”, `pipeline`은 “후보 수집 및 검증”으로 표시한다. 실행 중은 “현재 단계”, 종료 후에는 “실행 단계”라고 표현한다. API가 `null`을 주는 오프라인 SearchSession에는 없는 단계를 만들어 표시하지 않는다.
- `apps/frontend/src/components/agent-demo.tsx`: `source_status === "unverified"`이면 Personal 자격 상태를 “잠정 · 프로필 대비 적합/미충족” 또는 “잠정 · 자격 확인 필요”로 표시한다. 역할 아래에 원문 미확인 상태이며 지원 자격이 확정된 판단이 아니라는 안내를 추가했다. 출처 미확인으로 인한 보류 결과와 프로필 대비 계산값을 혼동하지 않도록 했다.

후보 ID와 검증 결과는 추가 데이터 구조 없이 기존 연결이 작동한다. 검색 후보 행은 `item.id`(예: `job_3`)를 보여주고 `item.assessment_id`가 있으면 해당 run 카드의 `#assessment-{run_id}`로 “검증 결과 보기” 링크를 만든다. 기존 링크가 있어 새 링크 체계는 추가하지 않았다.

비용/토큰 표시에는 손대지 않았다. 적응형 검색 완료 기록에는 이미 호출/토큰 및 저장된 추정 비용이 있고, assessment 이벤트에는 비용 필드가 없어 화면 간 완전한 동일 표시를 추가할 데이터가 없다.

## 브라우저 전후 기록

저장된 이전 DOM/API 기록을 로컬 브라우저에서 응답 가로채기로 표시해 새 UI와 비교했다. 원본 API JSON을 그대로 사용했고 응답 외부 전송은 없었다.

| 확인 사례 | 변경 전 | 변경 후 |
|---|---|---|
| 미확인 출처 + Personal 미충족 | 기존 캡처에는 `지원 자격 미충족`만 상태처럼 표시되고, 별도 설명은 원문 출처 잠정 분석 문구에 흩어져 있었다. | 역할 상태가 `잠정 · 프로필 대비 미충족`으로 바뀌고 바로 뒤에 확정된 자격 판단이 아니라는 안내가 보인다. |
| 검색 단계/후보 연결 | 검색 횟수와 후보 기록은 표시됐지만 단계 이름이 없었다. 후보 `job_3`에 `assessment_id`가 있으면 결과 링크가 제공됐다. | 저장 run의 `pipeline`이 `실행 단계 · 후보 수집 및 검증`으로 표시된다. 후보 ID 및 기존 검증 결과 링크가 유지된다. |
| 구조화 출력 실패 | reason 문구와 실행 기록이 표시됐다. | 같은 reason과 기록이 유지된다. stage 추가가 오류 문구를 바꾸지 않았다. |

스크린샷과 실행 근거: `services/agent/.agent-state/session-h-ux/20261222T-minimal-ux/`

- `before-unverified-personal.png`: 기존 사용자 검토에서 저장된 원본 화면 캡처
- `after-unverified-personal.png`: 저장된 API 상태를 사용한 후속 UI
- `after-stage-candidate-link.png`: 검색 단계 및 후보-to-assessment 연결
- `after-structured-output-failure.png`: 구조화 출력 실패 카드
- `evidence.json`: 입력 근거 및 확인 항목

## 검증 결과

- `npm run typecheck`: 통과
- 오프라인 E2E `shows adaptive offline search evidence and approves a discovered role`: 1 passed
- 출처 미확인 Personal, stage 및 assessment 링크, 구조화 출력 실패: 저장 API 응답을 브라우저에서 렌더링해 확인
- 브라우저 확인 시 실제 API 응답은 로컬에서 가로채어 저장 데이터를 사용했다. OpenAI/Tavily/Agent API 신규 호출은 0회, 신규 토큰 0, 신규 유료 비용 USD 0
- 오프라인 E2E는 기존 fixture와 시연 모델을 사용했다. live search는 시작하지 않았다.

## 남은 제약

기존 API의 `pipeline` 단계는 수집과 검증을 묶어 나타내며 세부 하위 단계는 주지 않는다. 화면은 `pipeline`을 세분화하거나 현재 수행 중인 내부 세부 작업을 추측하지 않는다. 오프라인 SearchSession의 `stage`는 `null`이라 별도 단계 라벨이 나타나지 않는다.
