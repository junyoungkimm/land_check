"""건물 외곽선+높이 → 지형에 앉힌 3D 메쉬 + 2D 풋프린트. 스펙 §2 building 단위.

기저=외곽선 꼭짓점 아래 지형 최저점(planted). 높이=height>levels×floor>default.
무효 외곽선은 buffer(0) 복구 후 MultiPolygon이면 .geoms 순회.
"""
import numpy as np
import trimesh
from shapely.geometry import Polygon, box

from .project import project_xy


def _height(b, floor_height, default_levels):
    """-> (높이 m, 실측여부)."""
    if b.get("height") is not None:
        return float(b["height"]), True
    if b.get("levels") is not None:
        return float(b["levels"]) * floor_height, True
    return default_levels * floor_height, False


def extrude_buildings(buildings, epsg, origin, elev_fn, floor_height, default_levels,
                      clipbox=None):
    """-> ([{"mesh","footprint_2d","holes_2d","assumed"}], warnings).

    clipbox=(minx,miny,maxx,maxy) 미터: 주면 경계에 걸친 건물을 DEM(bbox) 범위로
    '자르기'(반쪽 상자) — 도로·피복·마킹과 동일 패턴으로 지형 밖 돌출 제거(③).
    """
    results, warnings = [], []
    clip_rect = box(*clipbox) if clipbox is not None else None
    for b in buildings:
        try:
            fp = b.get("footprint") or []
            lons = [p[0] for p in fp]; lats = [p[1] for p in fp]
            if len(fp) < 3:
                warnings.append("건물 외곽선 <3점 — 스킵"); continue
            if not np.all(np.isfinite(lons)) or not np.all(np.isfinite(lats)):
                warnings.append("건물 좌표 비정상 — 스킵"); continue
            xs, ys = project_xy(lons, lats, epsg, origin)
            holes_xy = []
            for hole in (b.get("holes") or []):
                hx, hy = project_xy([p[0] for p in hole], [p[1] for p in hole], epsg, origin)
                holes_xy.append(list(zip(hx, hy)))
            poly = Polygon(list(zip(xs, ys)), holes_xy)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if poly.is_empty or poly.area < 1.0:
                warnings.append("건물 면적 <1㎡ 또는 무효 — 스킵"); continue
            if clip_rect is not None:                  # 경계 걸친 건물 자르기(③)
                poly = poly.intersection(clip_rect)
                if poly.is_empty or poly.area < 1.0:
                    warnings.append("건물 클립 범위 밖 — 스킵"); continue
            h, real = _height(b, floor_height, default_levels)
            base = min(elev_fn(p[0], p[1]) for p in fp)
            parts = list(poly.geoms) if poly.geom_type == "MultiPolygon" else [poly]
            for pg in parts:
                m = trimesh.creation.extrude_polygon(pg, height=h)
                m.apply_translation([0, 0, base])
                results.append({
                    "mesh": m,
                    "footprint_2d": [(float(x), float(y)) for x, y in pg.exterior.coords],
                    "holes_2d": [[(float(x), float(y)) for x, y in r.coords]
                                 for r in pg.interiors],
                    "assumed": not real,
                })
        except Exception:
            warnings.append("건물 처리 실패 — 스킵"); continue
    return results, warnings
