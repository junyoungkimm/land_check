import { MAX_SPAN_DEG } from "./constants";

// [west, south, east, north] — EPSG:4326, S1 계약과 동일 순서.
export type Bbox = [number, number, number, number];

export function spanDeg(b: Bbox): [number, number] {
  const [w, s, e, n] = b;
  return [e - w, n - s];
}

// S1(service/models.py)의 두 검증을 합친 단일 게이트: ①퇴화/역전(span<=0) 거부(S1의 w<e·s<n)
//   ②한 변 초과(span>MAX_SPAN_DEG) 거부, 같으면 허용. true면 S1이 받아들이는 bbox와 동치.
// 바이트 단위 동일: (span) > MAX_SPAN_DEG 면 거부, 같으면 허용.
// epsilon 없음 — JS와 파이썬의 IEEE-754 뺄셈 결과가 동일하므로 같은 입력엔 같은 판정.
// (126.9 같은 원점에서 "정확히 0.2" 박스는 뺄셈 노이즈로 0.2를 미세 초과 → S1도 프론트도 거부.
//  epsilon을 넣으면 프론트만 통과시켜 S1 400과 어긋나므로 쓰지 않는다 — 프론트/S1 패리티 우선.)
export function withinSpanGuard(b: Bbox): boolean {
  const [lon, lat] = spanDeg(b);
  return lon <= MAX_SPAN_DEG && lat <= MAX_SPAN_DEG && lon > 0 && lat > 0;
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

// 지도 사각형(폴리곤 외곽 링, [lon,lat] 위치 배열)에서 bbox 추출. 꼭짓점 순서 무관.
// 빈 링이면 null(지우개·미완성 도형 방어). MapCanvas finish 핸들러가 사용.
export function ringToBbox(ring: number[][]): Bbox | null {
  if (ring.length === 0) return null;
  let w = Infinity;
  let s = Infinity;
  let e = -Infinity;
  let n = -Infinity;
  for (const [lon, lat] of ring) {
    if (lon < w) w = lon;
    if (lon > e) e = lon;
    if (lat < s) s = lat;
    if (lat > n) n = lat;
  }
  return [w, s, e, n];
}

export function formatBbox(b: Bbox): string {
  const [w, s, e, n] = b;
  const f = (x: number) => x.toFixed(5);
  return `W ${f(w)} · S ${f(s)} · E ${f(e)} · N ${f(n)}`;
}

// 중심점(lat,lon) 둘레로 ±span/2 정사각 각도 bbox. 검색 결과→기본 제안 영역용.
// 경도 코사인 보정 생략(표시·변환 모두 각도 기준이라 일관). 기본 0.01°≈1km(계림동 데모 규모,
// MAX_SPAN_DEG=0.2 가드 내). (파라미터명은 모듈의 spanDeg() 함수와 혼동 없게 span으로 둔다.)
//
// ★좌표를 7자리로 반올림한다(필수). lon-h 뺄셈이 IEEE-754 노이즈를 만들어(예:
// 35.163-0.005=35.157999999999994, 15자리) terra-draw RectangleMode가 coordinatePrecision(기본 9)
// 초과로 간주해 addFeatures에서 "excessive precision"으로 거부 → 제안 사각형이 안 그려졌었다.
// 7자리(≈1cm)면 9 미만 여유 + S1 변환·표시(toFixed 5)에 충분. 반올림된 단일 값이 제안 사각형·
// bbox 상태·S1·표시 모두에 동일하게 흘러 사용자 드로우(terra-draw가 9자리로 반올림) 경로와 일관.
const SUGGEST_COORD_DECIMALS = 7;
function roundCoord(x: number): number {
  const f = 10 ** SUGGEST_COORD_DECIMALS;
  return Math.round(x * f) / f;
}
export function suggestBboxAround(lat: number, lon: number, span = 0.01): Bbox {
  const h = span / 2;
  return [roundCoord(lon - h), roundCoord(lat - h), roundCoord(lon + h), roundCoord(lat + h)];
}
