"""pavement.drape_pavement — 합성 지형/링, 네트워크 무관."""
import math

import numpy as np
from shapely.geometry import Polygon

from terrain_engine.pavement import drape_pavement
from terrain_engine.project import pick_belt, project_to_local, project_xy

BBOX = (126.9800, 37.5450, 126.9960, 37.5560)
# 언덕 중심(126.988, 37.5505)을 가로지르는 폭 있는 스트립
STRIP = [(126.986, 37.5500), (126.990, 37.5500),
         (126.990, 37.5515), (126.986, 37.5515)]
SMALL = [(126.987, 37.5500), (126.988, 37.5500),
         (126.988, 37.5505), (126.987, 37.5505)]


def _frame():
    epsg, _, _ = pick_belt((BBOX[0] + BBOX[2]) / 2)
    lons = np.linspace(BBOX[0], BBOX[2], 10); lats = np.linspace(BBOX[1], BBOX[3], 10)
    LO, LA = np.meshgrid(lons, lats)
    _, _, origin = project_to_local(LO.ravel(), LA.ravel(), epsg)
    return epsg, origin


def _hill(lon, lat):
    return 50.0 + 20.0 * math.exp(
        -(((lon - 126.988) / 0.003) ** 2 + ((lat - 37.5505) / 0.003) ** 2))


def _area2d(m):
    v = m.vertices[:, :2][m.faces]
    return float(np.abs((v[:, 1, 0] - v[:, 0, 0]) * (v[:, 2, 1] - v[:, 0, 1])
                        - (v[:, 2, 0] - v[:, 0, 0]) * (v[:, 1, 1] - v[:, 0, 1])).sum() / 2)


def test_drape_conforms_to_curved_terrain():
    """언덕 위 넓은 면 → Delaunay 순응(3D/2D≈1). earcut 긴 스팬 회귀 차단."""
    epsg, origin = _frame()
    res, warns = drape_pavement(
        [{"class": "road", "rings": [STRIP]}], epsg, origin, _hill, densify_m=5.0)
    assert len(res) == 1 and warns == []
    m = res[0]["mesh"]
    assert m.area / _area2d(m) < 1.05                     # 지형 순응
    el = np.linalg.norm(m.vertices[m.faces[:, [0, 1, 2]]]
                        - m.vertices[m.faces[:, [1, 2, 0]]], axis=2)
    assert el.max() < 25.0                                # 긴 스팬 부재(densify=5)


def test_drape_z_is_terrain_plus_offset():
    epsg, origin = _frame()
    res, _ = drape_pavement(
        [{"class": "road", "rings": [SMALL]}], epsg, origin,
        lambda lo, la: 50.0, densify_m=5.0)
    zs = res[0]["mesh"].vertices[:, 2]
    assert np.allclose(zs, 50.15)                         # 평지 50 + 기본 offset 0.15


def test_drape_concave_polygon_area_matches():
    """오목(L자) → 드레이프 2D 면적 ≈ 벡터 면적(볼록껍질 밖 중심점 필터 제거)."""
    epsg, origin = _frame()
    L = [(126.986, 37.5500), (126.990, 37.5500), (126.990, 37.5505),
         (126.9865, 37.5505), (126.9865, 37.5515), (126.986, 37.5515)]
    res, _ = drape_pavement(
        [{"class": "parking", "rings": [L]}], epsg, origin,
        lambda lo, la: 50.0, densify_m=5.0)
    xs, ys = project_xy([p[0] for p in L], [p[1] for p in L], epsg, origin)
    vec = Polygon(zip(xs, ys)).area
    assert abs(_area2d(res[0]["mesh"]) - vec) < vec * 0.03


def test_drape_skips_degenerate_and_ignores_nondraped():
    epsg, origin = _frame()
    collinear = [(126.986, 37.550), (126.988, 37.550), (126.990, 37.550)]
    res, warns = drape_pavement([
        {"class": "road", "rings": [collinear, SMALL]},   # 퇴화 스킵 + SMALL 수용
        {"class": "green", "rings": [SMALL]},             # 비-드레이프 → 무시(무경고)
    ], epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    assert len(res) == 1 and res[0]["class"] == "road"
    assert len(warns) == 1 and "퇴화" in warns[0]


def test_drape_default_offset_constant():
    from terrain_engine.pavement import DRAPE_OFFSET_M
    assert DRAPE_OFFSET_M == 0.15
