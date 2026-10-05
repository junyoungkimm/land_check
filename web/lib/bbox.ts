import { MAX_SPAN_DEG } from "./constants";

// [west, south, east, north] — EPSG:4326, S1 계약과 동일 순서.
export type Bbox = [number, number, number, number];

export function spanDeg(b: Bbox): [number, number] {
  const [w, s, e, n] = b;
  return [e - w, n - s];
}

// 부동소수 표현오차 흡수용 허용치. (126.9+0.2)-126.9 ≈ 0.20000000000000284 처럼
// 수학적으로 "정확히 같은 값"이 뺄셈 후 0.2를 미세 초과하는 걸 통과시키되,
// 실제 초과(+1e-6)는 여전히 거부 — 1e-15 수준 노이즈 ≪ 1e-9 ≪ 1e-6.
const SPAN_EPS = 1e-9;

// S1 MAX_SPAN_DEG 가드와 동일(초과만 거부, 정확히 같은 값은 허용).
export function withinSpanGuard(b: Bbox): boolean {
  const [lon, lat] = spanDeg(b);
  return (
    lon <= MAX_SPAN_DEG + SPAN_EPS &&
    lat <= MAX_SPAN_DEG + SPAN_EPS &&
    lon > 0 &&
    lat > 0
  );
}

const KM_PER_DEG_LAT = 111.32;

// 위도 코사인 보정 포함 근사 면적(㎢). 사이드바 표기용(정밀 측지 아님).
export function bboxAreaKm2(b: Bbox): number {
  const [w, s, e, n] = b;
  const midLatRad = (((s + n) / 2) * Math.PI) / 180;
  const heightKm = (n - s) * KM_PER_DEG_LAT;
  const widthKm = (e - w) * KM_PER_DEG_LAT * Math.cos(midLatRad);
  return widthKm * heightKm;
}

export function formatBbox(b: Bbox): string {
  const [w, s, e, n] = b;
  const f = (x: number) => x.toFixed(5);
  return `W ${f(w)} · S ${f(s)} · E ${f(e)} · N ${f(n)}`;
}
