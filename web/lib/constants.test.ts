import { describe, it, expect, test } from "vitest";
import {
  ALLOWED_FORMATS,
  MAX_SPAN_DEG,
  MAX_GRID,
  FORMAT_OPTIONS,
  GRID_PRESETS,
} from "./constants";
import { AUTH_UI_ENABLED } from "./constants";

describe("S1 미러 상수", () => {
  it("ALLOWED_FORMATS는 S1 service/models.py와 정확히 일치", () => {
    expect([...ALLOWED_FORMATS].sort()).toEqual(
      [
        "3ds",
        "colorplan_dxf",
        "contour_dxf",
        "fbx",
        "mesh_dxf",
        "obj",
        "siteplan_dxf",
        "skp",
        "stl",
      ].sort(),
    );
  });

  it("범위/격자 상한이 S1과 동일", () => {
    expect(MAX_SPAN_DEG).toBe(0.2);
    expect(MAX_GRID).toBe(400);
  });

  it("모든 FORMAT_OPTIONS.value는 ALLOWED_FORMATS에 속한다", () => {
    for (const opt of FORMAT_OPTIONS) {
      expect(ALLOWED_FORMATS.has(opt.value)).toBe(true);
    }
  });

  it("FORMAT_OPTIONS가 ALLOWED_FORMATS 9종을 모두 노출", () => {
    expect(new Set(FORMAT_OPTIONS.map((o) => o.value))).toEqual(ALLOWED_FORMATS);
  });

  it("GRID_PRESETS는 표준200·고해상400 (정확값, 모두 2..MAX_GRID 내)", () => {
    expect(GRID_PRESETS.map((p) => p.value)).toEqual([200, 400]);
    for (const p of GRID_PRESETS) {
      expect(p.value).toBeGreaterThanOrEqual(2);
      expect(p.value).toBeLessThanOrEqual(MAX_GRID);
    }
  });
});

test("AUTH_UI_ENABLED는 기본 false (데모는 로그인 UI 숨김)", () => {
  expect(AUTH_UI_ENABLED).toBe(false);
});
