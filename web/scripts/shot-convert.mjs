// /convert 사이드바 실시각 검증 — 평평슬래브·평탄화 제거, 품질만 남음 확인.
// node scripts/shot-convert.mjs
import { chromium } from "@playwright/test";

const OUT = process.env.SHOT_OUT || "/tmp";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });

const errors = [];
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
page.on("pageerror", (e) => errors.push("pageerror: " + e.message));

await page.goto("http://localhost:3000/convert", { waitUntil: "networkidle", timeout: 60000 });
await page.waitForTimeout(1500); // 지도·사이드바 렌더 안정화

const body = await page.evaluate(() => document.body.innerText);
const has = (t) => body.includes(t);
const checks = {
  "③ 옵션 섹션 있음": has("③ 옵션") || has("옵션"),
  "품질 컨트롤 있음": has("품질"),
  "변환하기 버튼 있음": has("변환하기"),
  "평평 슬래브 제거됨": !has("평평 슬래브"),
  "대지 평탄화 제거됨": !has("대지 평탄화"),
};
console.log("=== 사이드바 체크 ===");
for (const [k, v] of Object.entries(checks)) console.log(`  ${v ? "✅" : "❌"} ${k}`);
console.log("콘솔 에러:", errors.length ? errors : "없음");

await page.screenshot({ path: `${OUT}/convert-sidebar.png`, fullPage: false });
console.log(`스크린샷 → ${OUT}/convert-sidebar.png`);

await browser.close();
const ok = Object.values(checks).every(Boolean) && errors.length === 0;
console.log(ok ? "\nPASS" : "\nFAIL");
process.exit(ok ? 0 : 1);
