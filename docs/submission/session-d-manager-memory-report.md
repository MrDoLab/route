# Session D: Manager, Memory & Proactive Action 실험 기록

- 실행 ID: `ad380212-56ad-4d2d-bf23-233b32685ec7`
- 실행일: 2026-12-22
- 범위: Manager, 이벤트/상태 이력, 승인, 캘린더 행동
- 입력: 기존 phase2 fixture와 scripted mock model. 실제 OpenAI/Tavily 호출 없음.
- 격리: pytest의 임시 fixture 복사본과 임시 SQLite DB. 별도 URL identity probe도 in-memory SQLite 사용.

## 구조 및 관찰

`AgentManager.assess()`는 성공 이력에서 같은 사용자·job ID의 이전 실행을 읽는다. 공고·참조 문서 지문과 프로필 지문이 같고 최근 결정이 hold가 아니면 모델을 다시 부르지 않고 `silence/DUPLICATE_EVENT`를 기록한다. 조건이 달라지면 이전 응답을 Workflow와 최종 정책에 전달한다. 검증은 fingerprint/TTL 기반으로 재사용할 수 있다.

시연 경로는 세션별 SQLite scope를 사용한다. `ApprovalStore`는 추천/갱신 제안만 pending으로 저장한다. 승인 전에는 캘린더 row가 없고, 승인 시 현재 JD와 프로필 지문을 재검증한다. 캘린더는 URL key와 job ID에 unique 제약을 두며 갱신은 기존 calendar ID를 유지한다. 같은 승인 재요청은 완료 결과를 반환한다. 거절은 이력에 남고 일정 row를 만들지 않는다.

## 실험 결과

| 시나리오 | 기대/관찰 행동 | 결과 | 근거 |
|---|---|---|---|
| 1. 새 적합 공고 | recommend, pending 승인 | 통과 | `test_approval_update_rejection_and_isolation` |
| 2. 동일 공고 재발견 | silence, 새 승인 없음 | 통과. `DUPLICATE_EVENT`; pending 승인 수 그대로 | 같은 테스트, `test_scripted_graph` case 07 |
| 3. URL이 다른 동일 공고 | 동일 job ID로 합칠 근거 탐색 | 미지원 확인. in-memory probe에서 동일 company/title/JD와 URL 두 개는 별도 `local_*` ID 및 row 2개로 저장됨 | `WorkspaceRepository.save_postings()`는 canonical exact URL key만 비교. 내용 유사도나 cross-URL identity 판정 없음 |
| 4. 같은 회사의 다른 공고 | job 단위로 독립 평가 | 독립 ID로 처리됨. phase2 case 02는 ineligible/silence, case 03은 eligible/recommend | `test_scripted_graph` case 02, 03 |
| 5. 마감 연장 | 기존 일정이 있으면 update 제안 | 통과. 최초 승인 뒤 날짜 변경을 update하고 승인 시 같은 calendar ID의 날짜를 2099-04-07로 갱신 | `test_approval_update_rejection_and_isolation` |
| 6. 모집 종료 | silence | 정책 테스트 통과. 종료 상태와 마감 경과 모두 `RECRUITMENT_CLOSED` 처리 | `test_deadline_boundary`, `test_changed_hour_and_early_closure` (합성 정책 입력) |
| 7. 필수 조건 변경 | 변경 감지 후 재평가/update 검증 | 부분 검증. 문서 바이트/버전 변경 시 pending 승인을 실패 처리하는 것은 통과. 필수 조건만 바꾼 독립 end-to-end 이벤트는 기존 테스트에 없음 | `test_pending_approval_revalidates_current_revision_and_bytes` |
| 8. 프로필 변경 | 다시 personalization, 검증 facts는 재사용 가능 | 통과. 프로필 수정 후 `profile_updated`, recommendation; 검증 재사용 표시 | `test_approval_update_rejection_and_isolation`, `test_profile_update_reuses_facts_after_profile_change` |
| 9. 사용자 추천 거절 | 일정 미생성, 같은 상태 재알림 억제 | 통과. 거절 상태 유지; 동일 상태는 `NO_MATERIAL_CHANGE`, 이후 material change에서 다시 제안 | `test_rejected_posting_is_silent_until_a_material_change` |
| 10. hold 후 근거 추가 | 새 근거가 생기면 재평가 | 부분 검증. 근거 불충분 상태의 hold와 source 변경 시 cache 무효화/재검증은 각각 확인. 동일 hold 공고에 새 근거를 추가하는 연속 시나리오는 미실행 | case 09; `test_source_change_invalidates_cached_verification` |
| 11. 승인 후 중요 정보 변경 | update 제안, 승인 전 일정 유지, 승인 후 기존 일정 갱신 | 마감 변경은 통과. 승인 대기 중 원문 변경은 승인 실패로 차단. 중복 일정은 unique key/동시 승인 테스트에서 1개 유지 | demo approval tests |
| 12. 같은 평가 반복 | 추가 추천/부작용 없음 | 통과. 모델 호출 없이 duplicate silence; 같은 승인 재요청과 동시 승인도 같은 결과/일정 1개 | `test_approval_update_rejection_and_isolation`, `test_two_connections_cannot_register_the_same_approval` |

## Memory 비교

동일 이벤트를 같은 scope에서 실행한 첫 평가(A: 이전 상태 없음)는 recommend를 만들었다. 동일 지문 재입력(B: 이전 평가 있음)은 `silence/DUPLICATE_EVENT`였고 승인 제안 수는 늘지 않았다. 승인된 상태에서 마감 변경은 update, 승인 거절 뒤 동일 상태는 `NO_MATERIAL_CHANGE`, 프로필 변경 뒤에는 personal 판단을 재수행했다. 따라서 사용자 행동과 이전 상태가 같은 공고의 후속 행동을 바꾸는 경로는 관찰됐다.

이 비교는 deterministic scripted model 결과이며 실제 API 모델의 행동 품질을 나타내지 않는다. test 자체도 12개 시나리오 전부를 하나의 단일 timeline으로 완주한 것은 아니다. 표의 부분 검증 항목은 추가 end-to-end 입력이 필요하다.

## 정량 결과

- Manager/상태/승인 관련 회귀 묶음: **85 passed, 10 deselected** (`test_evaluation.py`, `test_demo.py`, `test_workspace.py`, `test_review.py`)
- Agent 전체 offline suite: **170 passed, 3 failed, 1 error, 11 deselected**
- 전체 suite의 Manager 승인·정책 실패는 전체 suite에서 Windows loopback socketpair 생성이 `WinError 10014`로 실패했으나, 해당 승인 테스트와 `invented_deadline` 테스트를 격리 재실행했을 때 각각 통과했다.
- 나머지 전체 suite 실패는 `test_search.py`에서 `search_results_per_query` 기본값 8과 기대값 5의 불일치로, 이번 담당 범위 밖이다.
- 동일 URL/공고 재추천율: 동일 job ID 및 동일 지문 반복에서 **0건**(covered fixture repeats)
- 중요 변경 감지율: 확인된 변경/승인 재검증 사례 **2/2 통과**(마감 변경, 원문 변경). 모집 조건 변경 일반화 지표로 해석하지 않음.
- 승인 정책 위반: **0건 관찰**. 승인 전 캘린더 row 0, 승인 후 1; 동시 승인 후 1.
- 반복 실행 일정 중복: **0건 관찰**.
- API 호출 / 토큰 / 추정 비용: **0 / 0 / $0** (scripted mock only)

## 결론 및 통합 주의사항

같은 job ID 안에서는 이전 평가, 프로필, proposal, 승인, calendar 상태를 실제로 반영해 반복 알림과 중복 일정을 막는다. 따라서 해당 범위에서는 상태를 기억하는 개인 Agent 행동 경로가 확인됐다. 전체 12개 변화 시나리오를 하나의 실험에서 완전히 검증한 것은 아니며, 특히 hold 뒤 신규 근거, 필수 조건 단독 변경, cross-URL 공고 식별은 추가 실험 대상이다.

cross-URL 동일 공고 자동 병합은 현재 수행하지 않는 편이 맞다. 같은 회사/직무/JD 텍스트만으로 서로 다른 공고를 합치면 별도 채용 건을 잘못 숨길 수 있다. 이를 해결하려면 발행자 ID나 공식 공고 ID 같은 추가 identity evidence가 필요하다. 이번 범위에서는 Manager, 정책, 검색 또는 검증 로직을 수정하지 않았다.
