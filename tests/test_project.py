import pytest
import math
import numpy as np
from pyproj import Geod
from terrain_engine.project import pick_belt, project_to_local


@pytest.mark.parametrize("lon,expected_epsg", [
    (124.71, 5185),   # 백령도 → 서부
    (126.98, 5186),   # 서울 → 중부
    (128.47, 5187),   # 설악산 → 동부
    (130.90, 5188),   # 울릉도 → 동해
    (126.0, 5185),    # 경계 중간(125/127에서 등거리) → min이 앞 belt 선택
])
def test_pick_belt(lon, expected_epsg):
    epsg, cm, warnings = pick_belt(lon)
    assert epsg == expected_epsg
    assert warnings == []


def test_pick_belt_outside_korea_warns():
    epsg, cm, warnings = pick_belt(139.7)  # 도쿄
    assert epsg == 5188  # 가장 가까운 belt로 진행 (스펙 §5: 경고 + 기본값)
    assert len(warnings) == 1
    assert "한국" in warnings[0]


# 서울 남산 일대 — PoC와 동일한 검증 지역
NAMSAN_BBOX = (126.9800, 37.5450, 126.9960, 37.5560)


def _namsan_grid(grid=20):
    lon_min, lat_min, lon_max, lat_max = NAMSAN_BBOX
    lons = np.linspace(lon_min, lon_max, grid)
    lats = np.linspace(lat_min, lat_max, grid)
    LO, LA = np.meshgrid(lons, lats)  # row 0 = lat_min
    return LO.ravel(), LA.ravel(), grid


def test_project_to_local_is_meters():
    lons, lats, grid = _namsan_grid()
    Xl, Yl, origin = project_to_local(lons, lats, 5186)
    # 로컬 원점 이동: 최솟값이 0
    assert Xl.min() == 0.0 and Yl.min() == 0.0
    # 이 BBox는 동서 약 1.4km — 도(degree)라면 0.016이 나옴 (단위 버그 탐지)
    assert 1000 < Xl.max() < 2000
    assert 800 < Yl.max() < 1600


def test_project_to_local_scale_within_tolerance():
    """투영 거리 vs 타원체 측지 거리 — 스펙 §4 축척 기준 0.1%."""
    lons, lats, grid = _namsan_grid()
    Xl, Yl, origin = project_to_local(lons, lats, 5186)
    geod = Geod(ellps="WGS84")
    lon_min, lat_min, lon_max, lat_max = NAMSAN_BBOX
    _, _, g_ew = geod.inv(lon_min, lat_min, lon_max, lat_min)
    p_ew = math.hypot(Xl[grid - 1] - Xl[0], Yl[grid - 1] - Yl[0])
    assert abs(p_ew - g_ew) / g_ew * 100 < 0.1


from terrain_engine.project import project_xy


def test_project_xy_shares_terrain_frame():
    """project_xy가 지형(project_to_local)과 동일 프레임을 재현하는지."""
    lons = np.array([126.980, 126.988, 126.996])
    lats = np.array([37.545, 37.550, 37.556])
    # 지형처럼 project_to_local로 origin 확보
    Xl, Yl, origin = project_to_local(lons, lats, 5186)
    # 같은 점을 project_xy로 투영 → 지형 로컬좌표와 일치해야
    Xx, Yy = project_xy(lons, lats, 5186, origin)
    np.testing.assert_allclose(Xx, Xl)
    np.testing.assert_allclose(Yy, Yl)


def test_project_xy_origin_offset():
    """origin 차감이 평행이동임을 확인 (상대 거리 보존)."""
    lons = np.array([126.980, 126.990]); lats = np.array([37.545, 37.545])
    X0, Y0 = project_xy(lons, lats, 5186, (0.0, 0.0))
    X1, Y1 = project_xy(lons, lats, 5186, (100.0, 200.0))
    np.testing.assert_allclose(X0 - X1, 100.0)
    np.testing.assert_allclose(Y0 - Y1, 200.0)
