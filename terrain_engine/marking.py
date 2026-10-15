"""차선 마킹(v2b) — NGII 도로중심선 → 드레이프 도로 위 얇은 마킹 오버레이 면. 스펙 2026-09-07.

중심선을 미터로 투영 → 평행 오프셋(가장자리·중앙·차로경계) → 리본 buffer → 점선 분할 →
pavement의 conform_ring_to_terrain으로 지형 순응(+0.17m). 출력은 pavement와 동형
[{"class": "marking_white"|"marking_yellow", "mesh"}] — 기존 드레이프 export 경로 재사용.
"""
import numpy as np
from shapely.geometry import LineString
from shapely.ops import substring

from .pavement import DRAPE_OFFSET_M, conform_ring_to_terrain
from .project import project_xy, unproject_xy

LANE_WIDTH_M = 3.25      # 한국 표준 차로폭(3.0~3.5) — 차도폭 산정 기준
MARKING_WIDTH_M = 0.15   # 마킹 선폭
MARKING_OFFSET_M = 0.02  # 도로(+0.15) 위 추가 들어올림 — z-fighting 회피
DASH_M = 3.0             # 점선 대시 길이
GAP_M = 5.0              # 점선 간격
MIN_MARKED_LANES = 4     # 이 미만(골목)은 마킹 없음
_MIN_RIBBON_AREA = 0.02  # 리본 순응 최소 면적(㎡) — 0.15m×짧은대시 통과
CENTERLINE_WIDTH_M = 0.15   # 도로중심선 리본 폭(m)
CENTERLINE_LIFT_M = 0.03    # 마킹(중앙선) 위로 살짝 — z-fighting 회피


def _dash_segments(line, dash=DASH_M, gap=GAP_M):
    """LineString → 점선 대시 조각 리스트(길이 dash, 간격 gap)."""
    segs, pos, L = [], 0.0, line.length
    while pos < L:
        segs.append(substring(line, pos, min(pos + dash, L)))
        pos += dash + gap
    return segs


def _marking_lines(centerline_m, lanes, cw):
    """중심선(미터) + 차도폭 cw → [(offset_line, class, dashed)] 마킹 선 스펙."""
    lane_w = cw / lanes
    specs = [(centerline_m, "marking_yellow", False)]           # 중앙선(노랑 실선)
    for d in (cw / 2.0, -cw / 2.0):                            # 가장자리선(흰 실선)
        specs.append((centerline_m.offset_curve(d), "marking_white", False))
    for k in range(1, lanes // 2):                            # 차로경계선(흰 점선)
        for d in (k * lane_w, -k * lane_w):
            specs.append((centerline_m.offset_curve(d), "marking_white", True))
    return specs


def _line_parts(line):
    """offset_curve 결과에서 유효 LineString 파트만 — 급커브 MultiLineString/빈 방어.

    substring(_dash_segments)은 LineString 전제라, 방어 없으면 convert 전체가 죽는다(리뷰).
    """
    parts = line.geoms if line.geom_type == "MultiLineString" else [line]
    return [p for p in parts
            if p.geom_type == "LineString" and not p.is_empty and p.length >= 0.1]


def _ribbon_rings(seg, epsg, origin):
    """선분 → 폭 buffer 리본 폴리곤들의 (lon,lat) 외곽 링 리스트."""
    ribbon = seg.buffer(MARKING_WIDTH_M / 2.0, cap_style="flat")
    polys = ribbon.geoms if ribbon.geom_type == "MultiPolygon" else [ribbon]
    rings = []
    for poly in polys:
        if poly.is_empty:
            continue
        rx, ry = poly.exterior.coords.xy
        rlon, rlat = unproject_xy(np.asarray(rx), np.asarray(ry), epsg, origin)
        rings.append(list(zip(rlon, rlat)))
    return rings


def generate_markings(roads, epsg, origin, elev_fn, densify_m, clipbox=None):
    """표준 도로 리스트 → 드레이프 마킹 면. -> ([{"class","mesh"}], warnings).

    lanes < MIN_MARKED_LANES면 스킵. 링 단위 try/except 격리(convert 중단 방지).
    """
    results, warnings = [], []
    offset = DRAPE_OFFSET_M + MARKING_OFFSET_M
    for road in roads:
        lanes = int(road.get("lanes") or 0)
        cl = road.get("centerline") or []
        if lanes < MIN_MARKED_LANES or len(cl) < 2:
            continue
        cw = lanes * LANE_WIDTH_M
        width = float(road.get("width") or 0.0)
        if width > 0:
            cw = min(cw, width)                    # rvwd 캡(보도 포함폭 과대 방지)
        cx, cy = project_xy(np.array([p[0] for p in cl]),
                            np.array([p[1] for p in cl]), epsg, origin)
        centerline_m = LineString(np.column_stack([cx, cy]))
        for line, cls, dashed in _marking_lines(centerline_m, lanes, cw):
            for part in _line_parts(line):
                for seg in (_dash_segments(part) if dashed else [part]):
                    for ring in _ribbon_rings(seg, epsg, origin):
                        try:
                            mesh, _note = conform_ring_to_terrain(
                                ring, epsg, origin, elev_fn, densify_m, offset,
                                clipbox, min_area=_MIN_RIBBON_AREA)
                        except Exception:
                            warnings.append(f"마킹({cls}) 처리 실패 — 스킵")
                            continue
                        if mesh is not None:       # 슬리버/클립밖은 조용히(마킹 다수)
                            results.append({"class": cls, "mesh": mesh})
    return results, warnings


def project_centerlines(roads, epsg, origin, clipbox=None):
    """도로중심선 → 미터 2D 폴리라인(+bbox 클립). siteplan 단일선용. -> [[(x,y),...], ...]."""
    from shapely.geometry import box
    clip = box(*clipbox) if clipbox else None
    out = []
    for road in roads:
        cl = road.get("centerline") or []
        if len(cl) < 2:
            continue
        cx, cy = project_xy(np.array([p[0] for p in cl]),
                            np.array([p[1] for p in cl]), epsg, origin)
        line = LineString(np.column_stack([cx, cy]))
        if clip is not None:
            line = line.intersection(clip)
            if line.is_empty:
                continue
        for part in (line.geoms if line.geom_type == "MultiLineString" else [line]):
            if part.geom_type == "LineString" and len(part.coords) >= 2:
                out.append([(float(x), float(y)) for x, y in part.coords])
    return out


def _centerline_rings(line_m, epsg, origin):
    """중심선 미터 LineString → 폭 buffer 리본의 (lon,lat) 외곽 링들."""
    ribbon = line_m.buffer(CENTERLINE_WIDTH_M / 2.0, cap_style="flat")
    polys = ribbon.geoms if ribbon.geom_type == "MultiPolygon" else [ribbon]
    rings = []
    for poly in polys:
        if poly.is_empty:
            continue
        rx, ry = poly.exterior.coords.xy
        rlon, rlat = unproject_xy(np.asarray(rx), np.asarray(ry), epsg, origin)
        rings.append(list(zip(rlon, rlat)))
    return rings


def generate_centerlines(roads, epsg, origin, elev_fn, densify_m, clipbox=None):
    """표준 도로 리스트 → 드레이프 중심선 리본 면(모든 도로). -> ([{"class","mesh"}], warnings).

    마킹과 독립(차로수 게이트 없음). 링 단위 try/except 격리(convert 중단 방지).
    """
    results, warnings = [], []
    offset = DRAPE_OFFSET_M + MARKING_OFFSET_M + CENTERLINE_LIFT_M
    for road in roads:
        cl = road.get("centerline") or []
        if len(cl) < 2:
            continue
        cx, cy = project_xy(np.array([p[0] for p in cl]),
                            np.array([p[1] for p in cl]), epsg, origin)
        line_m = LineString(np.column_stack([cx, cy]))
        for ring in _centerline_rings(line_m, epsg, origin):
            try:
                mesh, _note = conform_ring_to_terrain(
                    ring, epsg, origin, elev_fn, densify_m, offset,
                    clipbox, min_area=0.0)
            except Exception:
                warnings.append("도로중심선 처리 실패 — 스킵")
                continue
            if mesh is not None:
                results.append({"class": "road_centerline", "mesh": mesh})
    return results, warnings
