import { test, expect } from "@playwright/test";

test("검색 → 드롭다운 → 선택 시 입력 반영·드롭다운 닫힘", async ({ page }) => {
  await page.route("**/api/geocode**", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({ results: [{ name: "역삼동", lat: 37.5, lon: 127.03, kind: "district" }] }),
    }),
  );

  await page.goto("/convert");
  const box = page.getByRole("searchbox");
  await box.fill("역삼");

  const option = page.getByText("역삼동");
  await expect(option).toBeVisible();
  await option.click();

  await expect(box).toHaveValue("역삼동");
  await expect(page.getByText("역삼동", { exact: true })).toHaveCount(0); // 드롭다운 <li> 사라짐
});
