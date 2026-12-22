# Session D 후속: Continuous Agent Lifecycle

- 실행 ID: `0b347b3b-637b-462b-97d0-0e98ac14911d`
- 실행일: 2026-12-22
- 실행: `services/agent/tests/test_session_d_lifecycle.py::test_followup_continuous_lifecycle`
- 환경: phase2_08 fixture 복사본, 임시 SQLite `session-d-followup` scope, actual AgentManager/Workflow/ApprovalStore 경로
- 모델: scripted offline response. 실제 OpenAI·Tavily 요청 없음. 사용자/운영 캘린더 및 원본 fixture는 변경하지 않음.

## 연속 lifecycle

같은 `phase2_08` job ID와 `phase2_bachelor` 사용자로 한 DB에서 실행했다. publisher provenance 확인 상태와 수정 JD 본문은 임시 복사본에서만 바꿨다. 아래 ID는 run trace에서 그대로 가져왔다.

| 단계 | Assessment ID | 이전 Assessment | 입력/상태 변화 | 실제 결정 | Verification / Personal / cache | Proposal 및 Calendar |
|---|---|---|---|---|---|---|
| 출처 미확인 발견 | `a02fe608-2e17-4e22-b745-d082e548fc4f` | — | source `unverified` | `hold / SOURCE_UNCONFIRMED` | JD 읽음, verification `verified`, Personal `eligible`, 캐시 미사용. 서버 출처 gate가 최종 hold | proposal 0, calendar 0 |
| 공식 publisher 근거 확인 | `ab9e4932-2617-45a7-b87b-7a49a19e4157` | `a02fe608…` | 동일 JD·프로필, source `confirmed`; job fingerprint 변경 | `recommend / ELIGIBLE_OPPORTUNITY` | JD 재읽음, verification 재실행, Personal `eligible`, 캐시 미사용 | 같은 ID의 proposal pending, 승인 후 calendar `163092b9-b43e-49de-8b3c-dd3152dc7f36` 생성 |
| 동일 공고 재발견 | `6ca4e2b2-2d35-4358-9441-0af4d09c9493` | `ab9e4932…` | 지문 동일 | `silence / DUPLICATE_EVENT` | 모델·JD 조회 없음 | 기존 proposal completed, calendar ID 유지 |
| 저장된 마감 연장 revision | `320b4b1b-203f-4fc5-ac8b-32ab10fa6618` | `ab9e4932…` | 기존 phase2_08 `revised` fixture | `update / MATERIAL_CHANGE` | JD 재읽음, verification 재실행, Personal `eligible`, 캐시 미사용 | 승인 후 동일 calendar ID 갱신 |
| A. 학사 가능 → 석사 필수 | `7a1d0be6-823d-4270-bcc7-ad1630978eef` | `320b4b1b…` | 합성 JD 수정, 학사 조건을 석사 필수로 교체 | `silence / INELIGIBLE` | JD 재읽음, verification·Personal 재실행, `eligible → ineligible`, 캐시 미사용 | 새 proposal 없음. 기존 calendar는 그대로 유지 |
| B. 경력 필수, 보유 경험 충족 | `f7ccf82c-6a08-4565-976e-be18bccc9e38` | `320b4b1b…` | 합성 JD에서 필수 조건을 프로필이 충족하는 Python 서비스 경험으로 변경 | `update / MATERIAL_CHANGE` | JD 재읽음, verification·Personal 재실행, `ineligible → eligible`, 캐시 미사용 | 승인 후 동일 calendar ID 갱신 |
| C. 우대 조건 변경 | `15218eb0-10fc-4279-9476-35d0a9c0cc47` | `f7ccf82c…` | 합성 우대 조건 추가 | `update / MATERIAL_CHANGE` | JD 재읽음, verification·Personal 재실행, `eligible` 유지, 캐시 미사용 | 승인 후 동일 calendar ID 갱신 |
| 모집 종료 | `3fca4367-5627-4f43-87b2-5d7c499fdba6` | `15218eb0…` | 합성 공식 종료 문구/상태 | `silence / RECRUITMENT_CLOSED` | JD 재읽음, verification·Personal 실행, `eligible`이어도 종료 gate 우선, 캐시 미사용 | 기존 calendar는 그대로 유지 |

모든 단계에서 profile fingerprint는 동일했다. 각 변경은 job fingerprint를 바꿨다. 변경 평가마다 검증 캐시를 재사용하지 않고 `read_official_jd`가 호출됐다. 반복 동일 상태에서만 조회 없이 duplicate silence가 나왔다. 최초 recommendation은 source가 unverified여도 내부 Verification/Personal이 실행될 수 있지만 최종 출처 gate에서 hold되는 것을 확인했다.

Proposal 전이는 4건 모두 `pending → approved → completed`였고, recommend 및 3개 update가 하나의 Calendar ID로 연결됐다. 전체 lifecycle 끝에도 calendar row는 1개였다. 승인/갱신 흐름은 부작용 없이 같은 일정을 유지했다.

## 조건 변경 정책 판단

- **A 석사 필수:** 개인 적격성은 `ineligible`로 올바르게 바뀌었다. 현재 `final_decision()`은 적격 역할이 없으면 registered calendar 확인 전에 `silence/INELIGIBLE`을 반환한다. 그래서 변경 정보를 담은 update proposal은 생성되지 않고 이전 calendar row도 남는다. 사용자가 최신 run을 열면 결과를 확인할 수 있지만 별도 승인/알림 행동은 없다.
- **B 경력 조건:** profile 조건을 충족해 eligibility가 회복됐고, 승인된 기존 일정이 있으므로 update proposal로 연결됐다.
- **C 우대 조건:** 적격성은 그대로지만 `material_signature()`가 우대 조건 변경을 material change로 취급해 update proposal을 만들었다.
- **모집 종료:** 종료는 silence이며 기존 calendar row는 보존된다. 현재 action schema에는 일정 취소/철회 action이 없다.

A와 종료 처리의 원인은 코드의 early-return 순서와 action vocabulary다. 캘린더 갱신은 지원 적격자의 `recommend/update`에 한정되고, `silence`에는 승인 가능한 draft가 없다. 자동으로 기존 일정을 삭제하지 않는 것은 안전하지만, 사용자에게 일정 무효 또는 종료를 알려주는 명시 행동은 없다. 최소 후속 개선 후보는 일정 변경·철회 안내 proposal을 승인형으로 표현하는 정책/스키마 검토다. 이번 범위에서는 이를 임의로 추가하지 않았다.

## Hold 이후 근거 및 실제 모델 자료 조사

같은 lifecycle에서 source provenance를 `unverified → confirmed`로 변경했다. 첫 실행은 모델 분석 결과가 eligible이어도 hold, 두 번째는 변경된 job fingerprint로 Verification을 다시 수행하고 추천했다. 새 JD 본문을 읽었으며 cache 재사용은 0회였다. 이는 publisher provenance 근거가 추가된 합성 전환이다. 새 외부 문서 전체를 실제 fetch해서 더한 실험은 아니다.

저장된 paid-test report 10개에서 candidate provenance가 `confirmed`인 항목은 0개였다. 24개 unverified provenance 중 posting identifier match가 true인 것은 17개였지만, trusted publisher 근거가 없어 identity 연결의 증거로 쓰기 어렵다. observed link row 72개는 있었으나 해당 report candidate에서 확인 상태까지 연결된 것은 없었다.

저장된 live demo-state 3개에는 official JD 문서가 각각 있었지만 결과가 모두 hold였다. 하나는 token budget, 두 개는 `UNVERIFIED_FACTS`; personalization 0건, approval 0건이었다. 따라서 이 저장 실행은 실제 모델의 상태 해석과 추천/승인에서 출발하는 연속 lifecycle의 기준점으로 적합하지 않다. 이 실험에서 유료 API를 호출하지 않았다.

Cross-URL 판단 근거는 현 저장 자료에서 충분하지 않다. URL에서 추출된 posting identifier 일치만으로 alias URL을 같은 공고로 볼 수 없고, `posting_identifier_match=true` 역시 trusted publisher confirmation과 함께 있지 않았다. 공식 URL 관계와 수정 revision은 개별 탐색/fixture에 있으나, 서로 다른 URL 두 개가 같은 공고라는 신뢰 가능한 연결은 확인하지 못했다. 자동 병합은 하지 않는다.

## 실행 비용 및 검증

- Manager/Workflow/ApprovalStore 경로: 연속 실험 1건 통과
- JD 재검증: 7회. duplicate 단계는 0회
- 모델 응답: scripted mock만 사용. 기록 metadata의 합계 378 mock tokens; 실제 토큰·API 호출·비용은 0
- 새 코드: 테스트 전용 [test_session_d_lifecycle.py](../../services/agent/tests/test_session_d_lifecycle.py)
- 운영 Agent/정책 코드는 변경하지 않음
- `ruff check` 및 `ruff format --check` 대상으로 새 실험 테스트 파일 검증
- 기존 85개 regression 묶음은 재실행하지 않음

## 남은 실제 모델 검증 조건

실제 모델 lifecycle 검증은 승인된 예산, 재사용 가능한 official JD 원문과 확인된 publisher provenance, 같은 job의 baseline assessment가 필요하다. 현재 저장된 실제 결과는 전부 hold이므로 의미 있는 승인→변경→update 비교를 만들지 못한다. 유료 API 호출을 하지 않았으며, 저장 데이터만으로 이 간극을 대신했다고 해석하지 않는다.
