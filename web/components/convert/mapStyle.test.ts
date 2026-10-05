import { describe, it, expect } from "vitest";
import { buildMapStyle } from "./mapStyle";

describe("buildMapStyle", () => {
  it("env 타일 URL이 있으면 그 타일 + 주어진 attribution", () => {
    const style = buildMapStyle(
      "https://api.vworld.kr/req/wmts/1.0.0/KEY/Base/{z}/{y}/{x}.png",
      "출처: VWorld",
    );
    const src = style.sources.base as { tiles?: string[]; attribution?: string };
    expect(src.tiles?.[0]).toContain("vworld.kr");
    expect(src.attribution).toBe("출처: VWorld");
  });

  it("타일 URL 미설정 시 OSM 폴백 + ODbL 출처표시", () => {
    const style = buildMapStyle(undefined, undefined);
    const src = style.sources.base as { tiles?: string[]; attribution?: string };
    expect(src.tiles?.[0]).toContain("tile.openstreetmap.org");
    expect(src.attribution).toContain("OpenStreetMap");
  });

  it("단일 raster 레이어를 base source에 연결", () => {
    const style = buildMapStyle(undefined, undefined);
    expect(style.layers[0].type).toBe("raster");
    expect((style.layers[0] as { source?: string }).source).toBe("base");
  });

  it("커스텀 타일 + attribution 미설정이면 빈 문자열이 아니라 눈에 띄는 기본값(출처 누락 방지)", () => {
    // 운영자가 NEXT_PUBLIC_MAP_TILE_URL만 켜고 attribution을 깜빡해도 지도에 출처가
    // 조용히 사라지면 안 된다(VWorld 등 ToS는 출처표시 필수). fail-visible로 둔다.
    const style = buildMapStyle("https://tiles.example.com/{z}/{x}/{y}.png", undefined);
    const src = style.sources.base as { attribution?: string };
    expect(src.attribution).toBeTruthy();
    expect(src.attribution).not.toBe("");
  });

  it("커스텀 타일 + 빈 문자열 attribution도 기본값으로 대체(??가 아니라 || 의미)", () => {
    const style = buildMapStyle("https://tiles.example.com/{z}/{x}/{y}.png", "");
    const src = style.sources.base as { attribution?: string };
    expect(src.attribution).toBeTruthy();
  });
});
