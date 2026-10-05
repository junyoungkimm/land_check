import { describe, it, expect } from "vitest";
import { spanDeg, withinSpanGuard, bboxAreaKm2, formatBbox, ringToBbox, type Bbox } from "./bbox";
import { MAX_SPAN_DEG } from "./constants";

const gyerim: Bbox = [126.912, 35.158, 126.922, 35.168]; // 계림동 ~0.01°

describe("bbox 헬퍼", () => {
  it("spanDeg는 [lonSpan, latSpan] 반환", () => {
    const [lon, lat] = spanDeg(gyerim);
    expect(lon).toBeCloseTo(0.01, 6);
    expect(lat).toBeCloseTo(0.01, 6);
  });

  it("정상 영역은 가드 통과", () => {
    expect(withinSpanGuard(gyerim)).toBe(true);
  });

  it("경계값: 정확히 MAX_SPAN_DEG span은 통과(원점 0이라 뺄셈오차 없음)", () => {
    // 0.2 - 0 === 0.2 로 정확히 표현됨 → '같으면 허용' 의미를 깨끗이 검증.
    const exact: Bbox = [0, 0, MAX_SPAN_DEG, MAX_SPAN_DEG];
    expect(withinSpanGuard(exact)).toBe(true);
  });

  it("S1 패리티: 비-영 원점의 '정확히 0.2' 박스는 뺄셈 노이즈로 거부(S1 Python도 동일 거부)", () => {
    // (126.9+0.2)-126.9 === 0.20000000000000284 > 0.2 → JS/Python 동일. epsilon 없이 둘 다 거부.
    const noisy: Bbox = [126.9, 35.1, 126.9 + MAX_SPAN_DEG, 35.1 + MAX_SPAN_DEG];
    expect(spanDeg(noisy)[0]).toBeGreaterThan(MAX_SPAN_DEG);
    expect(withinSpanGuard(noisy)).toBe(false);
  });

  it("경계 초과: MAX_SPAN_DEG + epsilon 은 실패", () => {
    const tooBig: Bbox = [126.9, 35.1, 126.9 + MAX_SPAN_DEG + 1e-6, 35.1 + 0.05];
    expect(withinSpanGuard(tooBig)).toBe(false);
  });

  it("위/경도 어느 한 변만 초과해도 실패", () => {
    const tallThin: Bbox = [126.9, 35.1, 126.91, 35.1 + MAX_SPAN_DEG + 0.01];
    expect(withinSpanGuard(tallThin)).toBe(false);
  });

  it("면적은 양수이고 위도 보정(코사인) 반영 — 계림동 ~1㎢ 수준", () => {
    const area = bboxAreaKm2(gyerim);
    expect(area).toBeGreaterThan(0.5);
    expect(area).toBeLessThan(1.5);
  });

  it("formatBbox는 소수 5자리로 W/S/E/N 문자열", () => {
    const s = formatBbox(gyerim);
    expect(s).toContain("126.91200");
    expect(s).toContain("35.16800");
  });
});

describe("ringToBbox (지도 사각형 → bbox)", () => {
  it("폴리곤 외곽 링에서 [minLon,minLat,maxLon,maxLat] 추출(꼭짓점 순서 무관)", () => {
    // terra-draw 사각형 feature의 외곽 링(닫힌 링: 첫=끝). 순서가 뒤섞여도 동일 bbox.
    const ring: number[][] = [
      [126.922, 35.168],
      [126.912, 35.168],
      [126.912, 35.158],
      [126.922, 35.158],
      [126.922, 35.168],
    ];
    expect(ringToBbox(ring)).toEqual([126.912, 35.158, 126.922, 35.168]);
  });

  it("빈 링이면 null", () => {
    expect(ringToBbox([])).toBeNull();
  });
});
