import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import path from "node:path";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./vitest.setup.ts"],
    exclude: ["e2e/**", "node_modules/**"],
    passWithNoTests: true,
  },
  // .mts(ESM)라 __dirname이 없음 → import.meta.dirname(Node 20.11+/24) 사용.
  resolve: { alias: { "@": path.resolve(import.meta.dirname, ".") } },
});
