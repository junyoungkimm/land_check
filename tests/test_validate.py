import numpy as np
from terrain_engine.project import project_to_local
from terrain_engine.validate import scale_error_pct, unit_check

NAMSAN_BBOX = (126.9800, 37.5450, 126.9960, 37.5560)


def _projected_grid(grid=20):
    lon_min, lat_min, lon_max, lat_max = NAMSAN_BBOX
    LO, LA = np.meshgrid(np.linspace(lon_min, lon_max, grid),
                         np.linspace(lat_min, lat_max, grid))
    Xl, Yl, _ = project_to_local(LO.ravel(), LA.ravel(), 5186)
    return Xl, Yl, grid


def test_scale_error_correct_belt_under_tolerance():
    Xl, Yl, grid = _projected_grid()
    err = scale_error_pct(NAMSAN_BBOX, Xl, Yl, grid)
    assert 0.0 <= err < 0.1  # 스펙 §4 기준 (실측 0.0000%)


def test_scale_error_wrong_belt_detected():
    """울릉도를 서울 belt(5186)로 잘못 변환 → 0.1% 초과 검출 (poc/verify_scale 대조실험)."""
    bbox = (130.892, 37.4945, 130.908, 37.5055)
    lon_min, lat_min, lon_max, lat_max = bbox
    grid = 20
    LO, LA = np.meshgrid(np.linspace(lon_min, lon_max, grid),
                         np.linspace(lat_min, lat_max, grid))
    Xl, Yl, _ = project_to_local(LO.ravel(), LA.ravel(), 5186)  # 일부러 틀린 belt
    err = scale_error_pct(bbox, Xl, Yl, grid)
    assert err > 0.1  # 실측 약 0.147%


def test_unit_check():
    Xl, _, _ = _projected_grid()
    assert unit_check(Xl) is True          # 미터 (~1400m 폭)
    assert unit_check(Xl / 100000.0) is False  # 도(degree) 규모 — 단위 버그
