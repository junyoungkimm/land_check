// S1 service/models.py 의 상수 미러. 둘은 반드시 동일해야 한다(불일치 시 변환 거부).
export const ALLOWED_FORMATS = new Set<string>([
  "obj",
  "stl",
  "mesh_dxf",
  "contour_dxf",
  "siteplan_dxf",
  "colorplan_dxf",
  "skp",
  "fbx",
  "3ds",
]);

export const MAX_SPAN_DEG = 0.2; // bbox 한 변 최대 ~0.2도(≈20km)
export const MAX_GRID = 400; // 격자 상한(400²=16만 정점). 실사용 200.

export type FormatOption = {
  value: string; // S1 포맷 키
  label: string; // UI 표기
  group: "3d" | "dxf";
};

export const FORMAT_OPTIONS: FormatOption[] = [
  { value: "obj", label: "OBJ", group: "3d" },
  { value: "fbx", label: "FBX", group: "3d" },
  { value: "skp", label: "SketchUp", group: "3d" },
  { value: "3ds", label: "3DS", group: "3d" },
  { value: "stl", label: "STL", group: "3d" },
  { value: "siteplan_dxf", label: "배치도 DXF", group: "dxf" },
  { value: "contour_dxf", label: "등고선 DXF", group: "dxf" },
  { value: "mesh_dxf", label: "메쉬 DXF", group: "dxf" },
  { value: "colorplan_dxf", label: "채색도 DXF", group: "dxf" },
];

export const GRID_PRESETS: { value: number; label: string }[] = [
  { value: 200, label: "표준 (200)" },
  { value: 400, label: "고해상 (400)" },
];
