# Session D 마지막 후속: Material Change Policy Review

- 검토 ID: `63b1fac8-30cc-41b5-9550-e2da18036fef`
- 날짜: 2026-12-22
- 입력 근거: 앞선 continuous lifecycle 실행 `0b347b3b-637b-462b-97d0-0e98ac14911d`, 현재 Manager/policy/approval/demo UI 구현
- 성격: 코드 및 기존 실행 결과 검토. 실제 모델/API 호출 없음. 구현 변경 및 회귀 테스트 재실행 없음.

## 이전 제안 또는 승인 상태가 있는 공고

| 상황 | 서버 결정과 저장 | 기존 화면에서 확인 가능한 변경 사실 | 검토 |
|---|---|---|---|
| A. 처음 발견한 부적격 공고 | `silence/INELIGIBLE`, approval proposal 없음, calendar 없음 | 결정 사유와 직무별 지원 자격 상태 표시 | 현 정책 적절 |
| B. 추천/승인 뒤 필수 조건 변경으로 부적격 | `silence/INELIGIBLE`; 새 proposal 없음; 기존 calendar는 유지 | `AssessmentResponse`에 새 Verification/Personal 결과, decision reason, 이전 평가 ID가 저장된다. Demo view는 이전 검증과 비교한 조건 변경 목록을 계산해 `변경된 지원 조건`으로 보여준다. 카드에 새 적격성도 표시된다. | 중요 사실은 기존 평가 화면에서 전달된다. 별도 push 알림이나 사용자 승인형 철회 경로는 없다. |
| C. 추천/승인 뒤 모집 종료 | `silence/RECRUITMENT_CLOSED`; 새 일정 제안 없음; 기존 calendar는 유지 | decision reason에 종료가 표시된다. Demo view는 이전/현재 마감 표시를 비교하고, 새 JD의 종료 상태 및 근거를 카드에서 보여준다. | 종료 상태는 보이지만 기존 일정 취소 동작은 없다. |

실행 이력은 `runs`에 저장되고 demo UI는 `/demo/state`를 polling하며 각 실행을 카드로 보여준다. 따라서 사용자가 시연 화면을 열어 확인하는 기존 경로는 있다. 화면을 열지 않은 사용자에게 즉시 알리는 notification channel은 없다. 기존 UI는 recommendation이 사라진 사실 자체를 숨기지는 않는다. 승인 완료된 항목의 `completed` proposal 및 calendar도 별도 이력에 남는다.

## Action 및 승인 경로

현재 action은 `recommend`, `update`, `hold`, `silence`다. `ApprovalStore.append()`는 성공한 recommend/update만 pending approval로 저장한다. 등록 일정은 명시 승인 뒤에만 쓰거나 갱신한다. `draft_from_assessment()`는 scheduled/rolling 상태만 허용하고 closed 상태는 calendar 초안으로 만들지 않는다.

부적격 또는 종료를 `update`로 가장하면 지원 role이 없거나 closed deadline인 draft를 만들 수 없어 의미상 잘못되고 기존 calendar를 안전하게 변경할 방법도 없다. `recommend`도 새 부적격 추천이 되므로 부적절하다. 기존 action 안에 사용자 승인형 일정 철회/종료 조치를 나타낼 수 있는 안전한 경로는 없다. 이번에는 action schema나 calendar 동작을 변경하지 않았다.

작은 수정으로는 UI의 기존 `silence` 카드에 이전 추천/완료 일정의 영향 여부를 별도 문장으로 표시하는 방법이 있을 수 있다. Manager prompt에는 `previous_available`/`calendar_registered` boolean이 있지만, 실행 응답의 `previous_run_id`만으로 prior approval status를 알 수는 없다. DemoView에는 approval 목록이 따로 있으나 UI는 현재 assessment ID와 같은 proposal만 카드에 연결한다. 그래서 명시적으로 “이전 승인 일정 영향”이라고 표시하려면 해당 prior approval/calendar 관계를 이 assessment와 연결해 전달할 근거가 더 필요하다. 이를 새 상태 연결 규칙 없이 추정해서 표시하지 않았다. 승인형 철회/종료 조치 또는 알림이 필요해지면 schema·policy·UI가 함께 검토되어야 한다.

## 우대 조건 및 material signature

`material_signature()`는 deadline, common required/preferred, 직무별 required/preferred, unrestricted 여부, 근무 조건, 고용 형태를 포함한다. 조건은 category와 case-fold/공백 정규화한 text로 비교한다. 이 서명에 preferred 조건이 포함되어 있어 preferred 문구 변경도 material change가 된다. 연속 실험 C에서 우대 조건이 바뀌자 적격성은 그대로였지만 `update/MATERIAL_CHANGE`가 나왔다.

현재 코드는 preferred 문구가 사용자의 선호 또는 점수에 실제로 영향을 주었는지 구분하지 않는다. 대소문자·공백 차이는 정규화하지만 동의어, 의미가 같은 재서술, 단순 카피 편집은 판별하지 않는다. `personal_signature()`에는 qualification status가 있지만 capability/preference/career fit rating 변화는 포함되지 않는다. 따라서 지금의 구분은 “preferred 사실 텍스트가 바뀜”이며 “사용자에게 중요한 영향이 확인됨”은 아니다.

변경의 사용자 영향을 분류할 기준이나 검증 데이터 없이 우대 문구를 무시하거나 새로 가중하는 규칙은 안전하게 정할 수 없다. 현 signature는 변경을 놓치지 않는 보수적 방향을 택하고 있으나 과잉 update proposal 가능성이 있다. 이를 분류하려면 실사용 사례에서 선호 일치/불일치가 행동에 미치는 기준과 검증 결과가 먼저 필요하다. 이 검토에서는 규칙이나 LLM 호출을 추가하지 않았다.

## 결정

- A는 기존 silence 유지.
- B/C는 새로운 recommend/update를 만들지 않아도 현재 assessment와 기존 demo UI에서 변경 사유·조건·마감·적격성 결과를 확인할 수 있다. 화면 밖 즉시 알림 및 calendar 철회는 지원하지 않는다.
- 부적격/종료를 recommend 또는 update로 바꾸지 않는다. 승인 없는 calendar 삭제/수정도 하지 않는다.
- 동일 상태는 기존 fingerprint와 `NO_MATERIAL_CHANGE`/duplicate 경로로 억제된다. 이 작업에서 반복 알림이나 calendar 동작은 바꾸지 않았다.
- 우대 변경은 현재 텍스트 차이 기준을 유지한다. 근거 없는 영향 분류는 추가하지 않는다.
- 이 검토에서는 운영 코드와 schema를 변경하지 않았고, 이전에 통과한 lifecycle 전용 테스트 및 정적 검사 결과를 재사용했다. 기존 85개 회귀 묶음은 실행하지 않았다.

## Session C 실제 모델 통합 준비

Session C에서 실제 모델로 적격 공고 평가가 확보되면 기존 입력을 동일 job/user로 재사용한다. 우선 source provenance와 JD revision을 고정하고, baseline recommendation 및 승인 상태를 SQLite 복사본에 보존한다. 이후 필수 조건 변경과 모집 종료를 각각 한 번씩 평가해 verification cache invalidation, `previous_run_id`, UI condition/deadline delta, proposal 생성 여부, calendar ID 유지 여부를 확인할 수 있다.

실제 모델 비교는 승인된 호출 범위와 비용 상한이 정해질 때까지 실행하지 않는다. 이 보고의 앞선 lifecycle 결과는 scripted mock이며 실제 모델의 상태 변경 해석 결과로 간주하지 않는다. 추가 기능 개발은 여기서 멈추고 Session C 입력을 이용한 통합 검증을 대기한다.
