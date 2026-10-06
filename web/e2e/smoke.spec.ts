import { test, expect } from "@playwright/test";

test("랜딩 → 변환 툴 진입", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /3D·CAD/ })).toBeVisible();
  await page.getByRole("link", { name: /지금 시작하기/ }).click();
  await expect(page).toHaveURL(/\/convert/);
  await expect(page.getByText(/기본 영역이 제안됩니다/)).toBeVisible();
});

test("모킹 S1로 변환→완료 다운로드 흐름", async ({ page }) => {
  // /api/* 프록시를 브라우저 레벨에서 가로채 S1 없이 흐름만 검증.
  await page.route("**/api/jobs", (route) =>
    route.fulfill({ status: 202, json: { job_id: "e2e", status: "queued" } }),
  );
  await page.route("**/api/jobs/e2e", (route) =>
    route.fulfill({ status: 200, json: { job_id: "e2e", status: "done" } }),
  );
  await page.route("**/api/jobs/e2e/result", (route) =>
    route.fulfill({
      status: 200,
      headers: {
        "content-type": "application/zip",
        "content-disposition": 'attachment; filename="terrain.zip"',
      },
      body: Buffer.from([0x50, 0x4b, 0x03, 0x04]), // PK..
    }),
  );

  await page.goto("/convert");

  // 지도 드래그 대신 bbox 프로그램 주입. MapCanvas는 next/dynamic(ssr:false)로 지연 마운트되므로
  // __setBbox 훅이 준비될 때까지 기다린 뒤 호출한다.
  await page.waitForFunction(() => typeof (window as { __setBbox?: unknown }).__setBbox === "function");
  await page.evaluate(() =>
    (window as unknown as { __setBbox: (b: number[]) => void }).__setBbox([
      126.912, 35.158, 126.922, 35.168,
    ]),
  );

  await expect(page.getByRole("button", { name: /변환하기/ })).toBeEnabled();
  await page.getByRole("button", { name: /변환하기/ }).click();

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: /다운로드/ }).click();
  expect((await download).suggestedFilename()).toBe("terrain.zip");
});

test("지도에 사각형을 그리면 영역 등록 + maplibre 워커 에러 없음(렌더 회귀 가드)", async ({ page }) => {
  // 회귀 배경: maplibre v6 ESM 분리 워커는 Next 번들에서 blob 모듈워커로 인라인되며 import가
  // 풀리지 않아 "Worker failed to load"로 죽는다 → 터라드로우 GeoJSON 오버레이(그린 사각형)가
  // 렌더 안 됨. bbox 추출은 메인스레드라 동작해서 모킹 e2e(__setBbox)로는 안 잡혔다. v5는 자가완결
  // 워커라 정상. 이 테스트는 실제 마우스 드로우 + 워커 콘솔에러 0을 단언해 그 회귀를 막는다.
  const workerErrors: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error" && /Worker failed to load/i.test(m.text())) workerErrors.push(m.text());
  });

  await page.goto("/convert");
  await page.getByText(/기본 영역이 제안됩니다/).waitFor();
  const canvas = page.locator("canvas").first();
  await canvas.waitFor();
  await page.waitForTimeout(4000); // 지도 load → draw.start() 완료 대기

  const box = await canvas.boundingBox();
  if (!box) throw new Error("map canvas not found");
  // TerraDrawRectangleMode: 첫 코너 클릭 → 이동 → 반대 코너 클릭(finish).
  const p1 = { x: box.x + box.width * 0.4, y: box.y + box.height * 0.4 };
  const p2 = { x: box.x + box.width * 0.6, y: box.y + box.height * 0.6 };
  await page.mouse.click(p1.x, p1.y);
  await page.mouse.move((p1.x + p2.x) / 2, (p1.y + p2.y) / 2);
  await page.mouse.click(p2.x, p2.y);

  await expect(page.getByText(/㎢/)).toBeVisible();
  expect(workerErrors, `maplibre worker errors: ${workerErrors.join(" | ")}`).toHaveLength(0);
});
