import type { Feature, Polygon } from "geojson";
import type { Bbox } from "./bbox";

// bbox → terra-draw RectangleMode가 받아들이는 Feature. addFeatures는 다음을 모두 요구한다
// (설치본 terra-draw 1.36 소스 확인): ①id가 idStrategy와 일치(기본=UUID v4) ②properties.mode가
// 활성 모드명("rectangle")과 일치 ③유효 Polygon. id는 호출측이 crypto.randomUUID()로 생성해 전달.
// 링은 반시계로 닫아 자기교차 검증(ValidateNotSelfIntersecting)을 통과시킨다.
export function rectFeature(bbox: Bbox, id: string): Feature<Polygon, { mode: string }> {
  const [w, s, e, n] = bbox;
  return {
    id,
    type: "Feature",
    properties: { mode: "rectangle" },
    geometry: {
      type: "Polygon",
      coordinates: [
        [
          [w, s],
          [e, s],
          [e, n],
          [w, n],
          [w, s],
        ],
      ],
    },
  };
}
