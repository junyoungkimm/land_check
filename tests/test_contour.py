import numpy as np
from terrain_engine.contour import extract_contours


def _hill_grid(n=50):
    x = np.linspace(0, 1400.0, n)
    y = np.linspace(0, 1100.0, n)
    Xg, Yg = np.meshgrid(x, y)
    Zg = 50.0 + 200.0 * np.exp(-(((Xg - 700) / 300) ** 2 + ((Yg - 550) / 250) ** 2))
    return Xg, Yg, Zg


def test_contours_levels_within_dem_range():
    Xg, Yg, Zg = _hill_grid()
    contours = extract_contours(Xg, Yg, Zg, interval=10.0, major_every=5)
    assert len(contours) > 0
    zmin, zmax = float(Zg.min()), float(Zg.max())
    for c in contours:
        assert zmin < c["level"] < zmax          # 스펙 §4: DEM 범위 내
        assert c["level"] % 10.0 == 0.0          # 간격의 배수
        assert len(c["points"]) >= 2


def test_major_flag_at_50m_multiples():
    Xg, Yg, Zg = _hill_grid()
    contours = extract_contours(Xg, Yg, Zg, interval=10.0, major_every=5)
    majors = {c["level"] for c in contours if c["is_major"]}
    minors = {c["level"] for c in contours if not c["is_major"]}
    assert majors and all(lv % 50.0 == 0.0 for lv in majors)   # 계곡선 = 50m 배수
    assert minors and all(lv % 50.0 != 0.0 for lv in minors)


def test_points_within_grid_bounds():
    Xg, Yg, Zg = _hill_grid()
    for c in extract_contours(Xg, Yg, Zg, interval=10.0, major_every=5):
        arr = np.asarray(c["points"])
        assert arr[:, 0].min() >= 0 and arr[:, 0].max() <= 1400.0
        assert arr[:, 1].min() >= 0 and arr[:, 1].max() <= 1100.0


def test_flat_terrain_returns_empty():
    Xg, Yg, _ = _hill_grid()
    Zg = np.full_like(Xg, 100.0)  # 완전 평지 — 등고선 없음
    assert extract_contours(Xg, Yg, Zg, interval=10.0, major_every=5) == []
