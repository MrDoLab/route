import { expect as playwrightExpect, test } from "@playwright/test";

test.skip(!process.env.ROUTE_AGENT_MVP_E2E, "Start the loopback Agent MVP demo to run these tests.");
test.describe.configure({ timeout: 90_000 });
const expect = playwrightExpect.configure({ timeout: 20_000 });

test("replays a posting, approves it into the Agent demo calendar, and updates the same item", async ({ page, browser, baseURL }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "내 조건에 맞는 공고 찾기" }).click();
  await expect(page.getByRole("heading", { name: "내 조건에 맞는 공고 찾기" })).toBeVisible();
  const next = page.getByRole("button", { name: "다음 예시" });
  const calendar = page.getByRole("region", { name: "지원 마감 캘린더" });
  await next.click();
  const discovered = page.getByRole("article", { name: "API 개발 공고 발견" });
  await expect(discovered.getByText("승인 대기")).toBeVisible();
  await expect(calendar.locator(".calendar-event")).toHaveCount(0);
  await discovered.getByText("검증 근거 및 JD").click();
  await expect(discovered.getByText("필수: 학사 이상").first()).toBeVisible();
  await expect(discovered.getByText("지원 자격 충족")).toBeVisible();
  await discovered.getByRole("button", { name: "승인 및 캘린더 반영" }).click();
  await expect(discovered.getByText("실행 완료")).toBeVisible();
  await expect(discovered.getByRole("button", { name: "기존 ROUTE 공고로 가져오기" })).toHaveCount(0);
  await expect(calendar.getByRole("heading", { name: "2099년 3월" })).toBeVisible();
  await expect(calendar.locator(".calendar-event")).toHaveCount(1);

  const data = await (await page.request.get("/api/agent-demo")).json();
  const runId = data.approvals[0].run_id;
  const repeat = await page.request.post("/api/agent-demo", {
    headers: { origin: baseURL! }, data: { action: "approve", runId },
  });
  expect(repeat.ok()).toBe(true);
  const other = await browser.newContext({ baseURL });
  try {
    const cross = await other.request.post("/api/agent-demo", {
      headers: { origin: baseURL! }, data: { action: "approve", runId },
    });
    expect(cross.status()).toBe(404);
    const isolated = await (await other.request.get("/api/agent-demo")).json();
    expect(isolated.jobs).toEqual([]);
    expect(isolated.runs).toEqual([]);
  } finally { await other.close(); }

  await next.click();
  await expect(page.getByText("동일한 공고 및 사용자 상태를 이미 평가했습니다.")).toBeVisible();
  await next.click();
  const revised = page.getByRole("article", { name: "API 개발 공고 변경" });
  await expect(revised.getByLabel("변경된 마감")).toHaveText(/2099-03-31.*2099-04-07/);
  await revised.getByRole("button", { name: "승인 및 캘린더 반영" }).click();
  await expect(revised.getByText("실행 완료")).toBeVisible();
  await expect(calendar.getByRole("heading", { name: "2099년 4월" })).toBeVisible();
  await expect(calendar.locator(".calendar-event")).toHaveCount(1);
  const updated = await (await page.request.get("/api/agent-demo")).json();
  expect(updated.jobs).toHaveLength(1);
  expect(updated.jobs[0].id).toBe(data.jobs[0].id);
  expect(updated.jobs[0].deadlineDate).toBe("2099-04-07");
});

test("automatic replay emits the first event without an analysis request from the browser", async ({ page }) => {
  await page.goto("/agent-demo");
  await page.getByRole("button", { name: "예시 흐름 보기" }).click();
  await expect(page.getByRole("article", { name: "API 개발 공고 발견" }).getByText("승인 대기")).toBeVisible();
  await expect(page.getByRole("region", { name: "지원 마감 캘린더" }).locator(".calendar-event")).toHaveCount(0);
});

test("superseded and rejected proposals never create calendar entries", async ({ page }) => {
  await page.goto("/agent-demo");
  const next = page.getByRole("button", { name: "다음 예시" });
  const pending = page.getByRole("article", { name: "API 개발 공고 발견" }).filter({ hasText: "승인 대기" });
  await next.click();
  await expect(pending).toBeVisible();
  await next.click();
  await expect(page.getByText("동일한 공고 및 사용자 상태를 이미 평가했습니다.")).toBeVisible();
  await next.click();
  const revised = page.getByRole("article", { name: "API 개발 공고 변경" });
  await expect(revised.getByText("승인 대기")).toBeVisible();
  await pending.getByRole("button", { name: "승인 및 캘린더 반영" }).click();
  await expect(page.getByRole("article", { name: "API 개발 공고 발견" }).getByText("실행 실패")).toBeVisible();
  await revised.getByRole("button", { name: "거절" }).click();
  await expect(revised.getByText("거절", { exact: true })).toBeVisible();
  await expect(page.getByRole("region", { name: "지원 마감 캘린더" }).locator(".calendar-event")).toHaveCount(0);
});

test("stores distinct posting sources, runs offline assessment, and re-evaluates a changed profile", async ({ page }) => {
  await page.goto("/agent-demo");
  await page.getByText("실제 공고 입력", { exact: true }).click();
  await page.getByLabel("입력 방법").selectOption("separate");
  await page.getByLabel("출처 URL").fill("https://jobs.example.test/agent-input");
  await page.getByLabel("기업명").fill("테스트 기업");
  await page.getByLabel("공고명").fill("Backend Engineer");
  await page.getByRole("textbox", { name: "플랫폼 요약", exact: true }).fill("플랫폼 학력 요약");
  await page.getByRole("textbox", { name: "공식 JD", exact: true }).fill("필수: 학사 학위\n우대: 프로젝트 경험");
  await page.getByRole("button", { name: "공고 저장" }).click();
  const list = page.getByRole("region", { name: "가져온 공고" });
  await expect(list.getByText("Backend Engineer")).toBeVisible();
  await list.getByRole("button", { name: "자료와 버전" }).click();
  const snapshot = page.getByRole("region", { name: "공고 자료 상세" });
  await snapshot.getByText("수집 요약", { exact: true }).click();
  await expect(snapshot.getByText("플랫폼 학력 요약")).toBeVisible();
  await snapshot.getByText(/사용자 제공 JD/).click();
  await expect(snapshot.getByText(/필수: 학사 학위/)).toBeVisible();
  await list.getByRole("button", { name: "평가 실행" }).click();
  await expect(page.getByRole("article", { name: "Backend Engineer 공고 발견" }).getByText("보류", { exact: true })).toBeVisible();

  await page.getByText("내 지원 프로필", { exact: true }).click();
  await page.getByLabel("최종 학력").fill("학사");
  await page.getByLabel("전공", { exact: true }).fill("전산");
  await page.getByLabel("근무 지역 선호").fill("서울");
  await page.getByRole("button", { name: "프로필 저장" }).click();
  await expect(page.getByRole("article", { name: "Backend Engineer 프로필 변경" })).toBeVisible();
  await expect(page.getByText("전산", { exact: true })).toHaveCount(0);

  await page.getByLabel("입력 방법").selectOption("import");
  await page.getByRole("textbox", { name: "공고 JSON", exact: true }).fill(JSON.stringify([
    { title: "추가 AI 공고", source_url: "https://jobs.example.test/ai", documents: [{ text: "필수: Python" }] },
    { title: "추가 인턴 공고", source_url: "https://jobs.example.test/intern", documents: [{ text: "인턴 경험 우대" }] },
  ]));
  await page.getByRole("checkbox", { name: "가져온 후 자동 평가" }).check();
  await page.getByRole("button", { name: "공고 저장" }).click();
  await expect(list.getByText("추가 AI 공고")).toBeVisible();
  await expect(list.getByText("추가 인턴 공고")).toBeVisible();
  await expect(page.getByRole("article", { name: "추가 AI 공고 공고 발견" }).getByText("보류", { exact: true })).toBeVisible();
  await expect(page.getByRole("article", { name: "추가 인턴 공고 공고 발견" }).getByText("보류", { exact: true })).toBeVisible();
});

test("shows adaptive offline search evidence and approves a discovered role", async ({ page }) => {
  await page.goto("/agent-demo");
  const search = page.getByRole("region", { name: "적응형 공고 탐색" });
  await search.getByRole("textbox", { name: "검색 키워드" }).fill("AI, 개발");
  await search.getByRole("button", { name: "탐색 시작" }).click();
  await expect(search.getByRole("status")).toContainText("오프라인 가상 탐색");
  await expect(search.getByRole("listitem").filter({ hasText: /다른 출처 검색\s+ML Platform/ })).toBeVisible();
  await expect(search.getByText("API 개발 · ML Platform", { exact: true })).toBeVisible();
  const discovered = page.getByRole("article", { name: "API 개발 공고 발견" });
  await discovered.getByRole("button", { name: "승인 및 캘린더 반영" }).click();
  await expect(discovered.getByText("실행 완료")).toBeVisible();
  await expect(page.getByRole("region", { name: "지원 마감 캘린더" }).locator(".calendar-event")).toHaveCount(1);
});

test("explicitly imports a confirmed approved proposal into ROUTE storage for dashboard, calendar, and optimizer", async ({ page }) => {
  await page.route("**/api/agent-demo", async route => {
    const request = route.request();
    const url = new URL(request.url());
    if (request.method() !== "GET" || url.searchParams.has("view") || url.searchParams.has("jobId")) {
      await route.continue();
      return;
    }
    const response = await route.fetch();
    const state = await response.json() as {
      runs?: { assessment: Record<string, unknown> }[];
      approvals?: { draft: (Record<string, unknown> & { deadlineDate: string | null }) | null }[];
    };
    if (state.runs?.length) {
      const future = new Date(Date.now() + 2 * 24 * 60 * 60 * 1000);
      const parts = Object.fromEntries(new Intl.DateTimeFormat("en", {
        timeZone: "Asia/Seoul", year: "numeric", month: "2-digit", day: "2-digit",
      }).formatToParts(future).map(part => [part.type, part.value]));
      const deadlineDate = `${parts.year}-${parts.month}-${parts.day}`;
      state.runs = state.runs.map(run => ({ ...run, assessment: { ...run.assessment, source_status: "confirmed" } }));
      state.approvals = state.approvals?.map(item => item.draft
        ? { ...item, draft: { ...item.draft, deadlineDate } } : item);
    }
    await route.fulfill({ response, json: state });
  });

  await page.goto("/");
  await page.screenshot({ path: "../../docs/submission/session-f-followup-01-dashboard.png", fullPage: true });
  await page.getByRole("link", { name: "내 조건에 맞는 공고 찾기" }).click();
  await page.screenshot({ path: "../../docs/submission/session-f-followup-02-agent-entry.png", fullPage: true });
  await page.getByText("내 지원 프로필", { exact: true }).click();
  await page.locator('select[name="graduation_status"]').selectOption("expected");
  await page.locator('input[name="expected_graduation"]').fill("2027-02");
  await page.locator('input[name="education"]').fill("학사");
  await page.locator('input[name="major"]').fill("컴퓨터공학");
  await page.locator('textarea[name="skills"]').fill("Python\nTypeScript");
  await page.locator('textarea[name="experience"]').fill("학교 팀 프로젝트에서 REST API 구현");
  await page.locator('textarea[name="preferred_roles"]').fill("백엔드 개발\nAI 플랫폼 개발");
  await page.locator('textarea[name="preferred_career_levels"]').fill("신입");
  await page.locator('textarea[name="preferred_employment_types"]').fill("정규직");
  await page.locator('textarea[name="preferred_regions"]').fill("서울");
  await page.getByRole("button", { name: "프로필 저장" }).click();
  await expect(page.getByText("프로필을 저장했습니다.", { exact: true })).toBeVisible();
  const search = page.getByRole("region", { name: "적응형 공고 탐색" });
  await search.getByLabel("검색 키워드").fill("qzxv non-existent marine astrophysics");
  await search.getByRole("button", { name: "탐색 시작" }).click();
  await expect(search.getByRole("status")).toContainText("오프라인 가상 탐색");
  await expect(search.getByRole("listitem").filter({ hasText: /첫 검색.*qzxv/ })).toContainText("검색 결과 없음");
  await expect(search.getByRole("listitem").filter({ hasText: /범위 확장/ }).first()).toBeVisible();
  await expect(search.getByText("발견된 검색어", { exact: false }).first()).toBeVisible();
  await page.screenshot({ path: "../../docs/submission/session-f-followup-03-profile-search.png", fullPage: true });
  await page.getByRole("button", { name: "다음 예시" }).click();
  const card = page.getByRole("article", { name: "API 개발 공고 발견" });
  await expect(card.getByText("승인 대기")).toBeVisible();
  await card.locator("summary", { hasText: "검증 근거 및 JD" }).first().click();
  await expect(card.getByText("필수: 학사 이상").first()).toBeVisible();
  await page.screenshot({ path: "../../docs/submission/session-f-followup-04-evidence.png", fullPage: true });
  await card.getByRole("button", { name: "승인 및 캘린더 반영" }).click();
  await expect(card.getByText("실행 완료")).toBeVisible();
  const importButton = card.getByRole("button", { name: "기존 ROUTE 공고로 가져오기" });
  await expect(importButton).toBeVisible();
  await importButton.click();
  await expect(card.getByRole("status")).toContainText("기존 ROUTE 브라우저 저장소에 공고를 저장했습니다");

  await page.goto("/");
  const calendar = page.getByRole("region", { name: "지원 마감 캘린더" });
  await expect(calendar.locator(".calendar-event")).toHaveCount(1);
  await page.screenshot({ path: "../../docs/submission/session-f-followup-05-imported-calendar.png", fullPage: true });
  await page.getByRole("button", { name: "모든 공고" }).click();
  await expect(page.getByRole("checkbox", { name: "ROUTE 가상 채용 API 개발 비교 선택" })).toBeVisible();
  await page.getByRole("button", { name: "공고 등록" }).click();
  await page.getByRole("button", { name: /직접 입력하기/ }).click();
  await page.getByLabel("기업명", { exact: true }).fill("ROUTE 연습");
  await page.getByLabel("직무", { exact: true }).fill("테스트 개발자");
  await page.getByLabel("마감 상태").selectOption("scheduled");
  await page.locator('input[type="date"]').last().fill("2099-04-20");
  await page.locator('input[type="time"]').fill("18:00");
  await page.getByLabel("원본 공고 URL").fill("https://jobs.example.test/manual-optimizer-practice");
  await page.getByRole("button", { name: "확인 후 등록" }).click();
  await expect(page.getByRole("status")).toContainText("캘린더에 공고를 등록했습니다");
  await page.getByRole("button", { name: "모든 공고" }).click();
  await page.getByRole("checkbox", { name: "ROUTE 가상 채용 API 개발 비교 선택" }).check();
  await page.getByRole("checkbox", { name: "ROUTE 연습 테스트 개발자 비교 선택" }).check();
  await page.getByRole("button", { name: "선택한 공고 비교하기" }).click();
  await page.getByLabel("ROUTE 가상 채용 준비 시간").fill("4");
  await page.getByLabel("ROUTE 가상 채용 우선순위 점수").fill("80");
  await page.getByLabel("ROUTE 연습 준비 시간").fill("3");
  await page.getByLabel("ROUTE 연습 우선순위 점수").fill("70");
  await page.getByLabel("하루 가용 시간").fill("3");
  await page.getByLabel("오늘 남은 시간").fill("2");
  await page.getByRole("button", { name: "비교하기" }).click();
  await expect(page.getByRole("heading", { name: "비교 결과" })).toBeVisible();
  await expect(page.getByRole("region", { name: "추천 지원 조합" })).toBeVisible();
  await page.screenshot({ path: "../../docs/submission/session-f-followup-06-optimizer.png", fullPage: true });

  await page.reload();
  await expect(page.getByRole("region", { name: "지원 마감 캘린더" }).locator(".calendar-event")).toHaveCount(1);
  const localData = await page.evaluate(() => ({
    jobs: JSON.parse(localStorage.getItem("deadline-note:jobs:v1") ?? "{}").jobs ?? [],
    links: JSON.parse(localStorage.getItem("route:agent-proposal-links:v1") ?? "[]"),
  }));
  expect(localData.jobs).toHaveLength(2);
  expect(localData.links).toHaveLength(1);
  expect(localData.links[0].jobId).toBe(localData.jobs[0].id);
});
