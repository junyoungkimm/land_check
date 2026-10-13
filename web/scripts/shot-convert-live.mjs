// 진짜 end-to-end: 브라우저→프록시→S1→엔진. 계림동 그리기→변환→자동 flat→다운로드.
// 사전: S1(:8000) + web dev(S1_BASE_URL=:8000) 기동. node scripts/shot-convert-live.mjs
import { chromium } from "@playwright/test";

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const errors = [];
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
page.on("pageerror", (e) => errors.push("pageerror: " + e.message));

let postOptions = null;
const statuses = [];
page.on("request", (req) => {
  if (req.method() === "POST" && /\/api\/jobs$/.test(req.url())) {
    try { postOptions = JSON.parse(req.postData()).options; } catch {}
  }
});
page.on("response", async (resp) => {
  if (/\/api\/jobs\/[\w-]+$/.test(resp.url())) {
    try { statuses.push(await resp.json()); } catch {}
  }
});

await page.goto("http://localhost:3000/convert", { waitUntil: "domcontentloaded", timeout: 60000 });
await page.waitForFunction(() => typeof window.__setBbox === "function", { timeout: 30000 });
await page.evaluate(() => window.__setBbox([126.9155, 35.1589, 126.9265, 35.1679])); // 계림동
await page.getByRole("button", { name: /변환하기/ }).click();

await page.getByRole("button", { name: /다운로드/ }).waitFor({ timeout: 120000 });
const dl = page.waitForEvent("download");
await page.getByRole("button", { name: /다운로드/ }).click();
const file = (await dl).suggestedFilename();

const done = statuses.find((s) => s.status === "done");
console.log("=== 진짜 end-to-end 결과 ===");
console.log("  POST options:", JSON.stringify(postOptions));
console.log("  done.terrain_mode:", done?.terrain_mode, "| n_buildings:", done?.n_buildings, "| empty:", done?.empty);
console.log("  download:", file);
console.log("  콘솔 에러:", errors.length ? errors : "없음");
await browser.close();

const ok = postOptions?.auto_terrain === true && done?.terrain_mode === "flat"
  && file === "terrain.zip" && errors.length === 0;
console.log(ok ? "\nPASS (계림동 도심 → 자동 flat → 다운로드)" : "\nFAIL");
process.exit(ok ? 0 : 1);
