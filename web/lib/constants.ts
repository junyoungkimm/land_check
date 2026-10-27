// S1 service/models.py 의 상수 미러. 둘은 반드시 동일해야 한다(불일치 시 변환 거부).
// 포맷 목록은 FORMAT_KEYS 하나가 단일 출처 — ALLOWED_FORMATS/FormatKey 모두 여기서 파생.
// (models.py 변경 시 동기화 필요. 드리프트 가드: tests/service/test_constants_drift.py = pytest fail.)
export const FORMAT_KEYS = [
  "obj",
  "stl",
  "mesh_dxf",
  "contour_dxf",
  "siteplan_dxf",
  "colorplan_dxf",
  "skp",
  "fbx",
  "3ds",
] as const;

// 포맷 키 유니온 — FORMAT_OPTIONS.value 오타를 컴파일타임에 차단.
export type FormatKey = (typeof FORMAT_KEYS)[number];

export const ALLOWED_FORMATS = new Set<FormatKey>(FORMAT_KEYS);

export const MAX_SPAN_DEG = 0.2; // bbox 한 변 최대 ~0.2도(≈20km)
export const MAX_GRID = 400; // 격자 상한(400²=16만 정점). 실사용 200.

export type FormatOption = {
  value: FormatKey; // S1 포맷 키 (유니온 — 허용값만)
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

// 로그인/계정 UI 휴면 스위치. 기본 false = 무료 데모는 로그인 없는 상태 유지(전환율).
// S5 상용 전환 때 true로 켜고 web/lib/auth.tsx의 mock을 실제 인증으로 교체.
export const AUTH_UI_ENABLED = false;
