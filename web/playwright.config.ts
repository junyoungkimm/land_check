import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  use: { baseURL: "http://localhost:3100" },
  webServer: {
    command: "npm run build && npx next start -p 3100",
    url: "http://localhost:3100",
    timeout: 180_000,
    reuseExistingServer: false,
    // S1은 안 띄움 — /api/jobs* 는 page.route로 모킹하므로 프록시 상류는 호출되지 않는다.
    // 타일은 빈 값 → OSM 폴백(개발 전용).
    env: { S1_BASE_URL: "http://localhost:9", NEXT_PUBLIC_MAP_TILE_URL: "" },
  },
});
