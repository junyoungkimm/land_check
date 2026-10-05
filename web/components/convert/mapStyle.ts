import type { StyleSpecification } from "maplibre-gl";

const OSM_TILES = "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
const OSM_ATTR = "© OpenStreetMap contributors";

// 지도 배경 스타일을 조립한다. env 타일 URL이 있으면 사용, 없으면 OSM 폴백(개발 전용).
export function buildMapStyle(tileUrl?: string, attribution?: string): StyleSpecification {
  const tiles = tileUrl ? [tileUrl] : [OSM_TILES];
  const attr = tileUrl ? (attribution ?? "") : OSM_ATTR;
  return {
    version: 8,
    sources: {
      base: { type: "raster", tiles, tileSize: 256, attribution: attr },
    },
    layers: [{ id: "base", type: "raster", source: "base" }],
  };
}
