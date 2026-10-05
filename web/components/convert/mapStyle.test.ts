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
});
