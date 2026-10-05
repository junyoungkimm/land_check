import { test, expect } from "@playwright/test";

test("랜딩 → 변환 툴 진입", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /3D·CAD/ })).toBeVisible();
  await page.getByRole("link", { name: /지금 시작하기/ }).click();
  await expect(page).toHaveURL(/\/convert/);
  await expect(page.getByText(/영역을 그리세요/)).toBeVisible();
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
