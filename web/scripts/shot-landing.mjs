// 랜딩 실시각 검증 — dev(:3000) 캡처 + 콘솔 에러 수집. node scripts/shot-landing.mjs
import { chromium } from "@playwright/test";

const OUT = process.env.SHOT_OUT || "/tmp";
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });

const errors = [];
page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
page.on("pageerror", (e) => errors.push("pageerror: " + e.message));

await page.goto("http://localhost:3000/", { waitUntil: "networkidle", timeout: 60000 });

// 폰트·언어·메타 실측
const docInfo = await page.evaluate(() => {
  const cs = (sel) => getComputedStyle(document.querySelector(sel)).fontFamily;
  return {
    lang: document.documentElement.lang,
    title: document.title,
    h1Font: cs("h1"),
    bodyFont: cs("body"),
  };
});
console.log("DOC:", JSON.stringify(docInfo, null, 2));

// 쇼케이스 섹션 이미지가 실제 로드됐는지 확인
await page.getByText("실제 데이터로 만든 모델").scrollIntoViewIfNeeded();
await page.waitForTimeout(800);

const imgs = await page.locator("section img").evaluateAll((els) =>
  els.map((e) => ({
    src: e.getAttribute("src"),
    w: e.naturalWidth,
    h: e.naturalHeight,
    loaded: e.complete && e.naturalWidth > 0,
  })),
);

await page.screenshot({ path: `${OUT}/landing-full.png`, fullPage: true });
const section = page
  .locator("section")
  .filter({ has: page.getByText("실제 데이터로 만든 모델") });
await section.screenshot({ path: `${OUT}/showcase.png` });

console.log("IMAGES:", JSON.stringify(imgs, null, 2));
console.log("LANDING_CONSOLE_ERRORS:", errors.length, errors.slice(0, 10));

// /convert 회귀 — shadcn 토큰 매핑 후 레이아웃·버튼·지도 정상인지
const convErrors = [];
const conv = await browser.newPage({ viewport: { width: 1280, height: 900 } });
conv.on("console", (m) => m.type() === "error" && convErrors.push(m.text()));
conv.on("pageerror", (e) => convErrors.push("pageerror: " + e.message));
await conv.goto("http://localhost:3000/convert", { waitUntil: "networkidle", timeout: 60000 });
await conv.waitForTimeout(1200);
await conv.screenshot({ path: `${OUT}/convert.png` });
console.log("CONVERT_CONSOLE_ERRORS:", convErrors.length, convErrors.slice(0, 10));

await browser.close();
