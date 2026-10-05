import { describe, it, expect } from "vitest";
import { rectFeature } from "./rectFeature";
import { ringToBbox, type Bbox } from "./bbox";

const gyerim: Bbox = [126.912, 35.158, 126.922, 35.168];

describe("rectFeature (bbox → terra-draw 사각형)", () => {
  it("terra-draw 요구 모양: id·type·properties.mode·Polygon", () => {
    const f = rectFeature(gyerim, "11111111-2222-4333-8444-555555555555");
    expect(f.id).toBe("11111111-2222-4333-8444-555555555555");
    expect(f.type).toBe("Feature");
    expect(f.properties.mode).toBe("rectangle");
    expect(f.geometry.type).toBe("Polygon");
  });

  it("외곽 링은 닫힌 5점이고 ringToBbox로 원래 bbox 복원(왕복)", () => {
    const f = rectFeature(gyerim, "id-1");
    const ring = f.geometry.coordinates[0];
    expect(ring.length).toBe(5);
    expect(ring[0]).toEqual(ring[4]); // 닫힘
    expect(ringToBbox(ring)).toEqual(gyerim);
  });
});
