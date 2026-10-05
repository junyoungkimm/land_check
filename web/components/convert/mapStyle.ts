import type { StyleSpecification } from "maplibre-gl";

const OSM_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const OSM_ATTR = "© OpenStreetMap contributors";
// 커스텀 타일에 attribution이 비어 있을 때의 fail-visible 기본값. 출처가 조용히 사라지면
// VWorld 등 ToS(출처표시 필수)를 위반하므로, 빈 값 대신 설정 누락을 눈에 보이게 한다.
const MISSING_ATTR = "지도 출처 미표기 — NEXT_PUBLIC_MAP_ATTRIBUTION 설정 필요";

// 지도 배경 스타일을 조립한다. env 타일 URL이 있으면 사용, 없으면 OSM 폴백(개발 전용).
export function buildMapStyle(tileUrl?: string, attribution?: string): StyleSpecification {
  const tiles = tileUrl ? [tileUrl] : [OSM_TILES];
  // 커스텀 타일이면 attribution 필수 — 미설정/빈 문자열이면(|| 사용) 조용히 비우지 않고 경고 문구.
  const attr = tileUrl ? attribution || MISSING_ATTR : OSM_ATTR;
  return {
    version: 8,
    sources: {
      base: { type: "raster", tiles, tileSize: 256, attribution: attr },
    },
    layers: [{ id: "base", type: "raster", source: "base" }],
  };
}
