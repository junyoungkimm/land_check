import numpy as np
from terrain_engine.slab import build_slabs
from tests.test_pavement import _frame


def test_build_slabs_extrudes_clean_polygons():
    """클래스 링 → 얇은 슬래브. 인도가 도로보다 0.14m 위, 경계 클린."""
    epsg, origin = _frame()
    road = [(126.986, 37.550), (126.988, 37.550), (126.988, 37.5505), (126.986, 37.5505)]
    side = [(126.9865, 37.5510), (126.9875, 37.5510), (126.9875, 37.5512), (126.9865, 37.5512)]
    slabs = build_slabs({"road": [road], "sidewalk": [side]}, epsg, origin,
                        clipbox=None, smooth_deg=0.0, thickness=0.1)
    by = {s["class"]: s["mesh"] for s in slabs}
    assert "road" in by and "sidewalk" in by
    assert abs(by["sidewalk"].vertices[:, 2].min()
               - by["road"].vertices[:, 2].min() - 0.14) < 1e-6


def test_build_slabs_carve_all_classes():
    """전 클래스 priority carve — 인도가 도로를 파내 도로 면적 감소."""
    epsg, origin = _frame()
    road = [(126.986, 37.550), (126.990, 37.550), (126.990, 37.552), (126.986, 37.552)]
    side = [(126.987, 37.550), (126.988, 37.550), (126.988, 37.552), (126.987, 37.552)]
    solo = build_slabs({"road": [road]}, epsg, origin, None, 0.0)
    both = build_slabs({"road": [road], "sidewalk": [side]}, epsg, origin, None, 0.0)
    a_solo = [s["mesh"] for s in solo if s["class"] == "road"][0].area
    a_both = [s["mesh"] for s in both if s["class"] == "road"][0].area
    assert a_both < a_solo


def test_build_slabs_ground_quad():
    """ground_extent 주면 바닥판 슬래브 추가."""
    epsg, origin = _frame()
    slabs = build_slabs({}, epsg, origin, None, 0.0,
                        ground_extent=(0.0, 0.0, 100.0, 100.0))
    assert any(s["class"] == "ground" for s in slabs)
