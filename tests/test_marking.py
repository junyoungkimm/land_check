"""marking.generate_markings — 합성 중심선, 네트워크 무관."""
import numpy as np

from terrain_engine.marking import generate_markings
from terrain_engine.pavement import DRAPE_OFFSET_M
from terrain_engine.project import pick_belt, project_to_local

BBOX = (126.9800, 37.5450, 126.9960, 37.5560)


def _frame():
    epsg, _, _ = pick_belt((BBOX[0] + BBOX[2]) / 2)
    lons = np.linspace(BBOX[0], BBOX[2], 10); lats = np.linspace(BBOX[1], BBOX[3], 10)
    LO, LA = np.meshgrid(lons, lats)
    _, _, origin = project_to_local(LO.ravel(), LA.ravel(), epsg)
    return epsg, origin


_LINE = [(126.986, 37.5505), (126.990, 37.5505)]   # 동서 직선 ~400m


def test_marking_1lane_skipped():
    epsg, origin = _frame()
    res, _ = generate_markings(
        [{"centerline": _LINE, "lanes": 1, "width": 3.0, "median": False}],
        epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    assert res == []


def test_marking_4lane_has_edge_center_divider():
    epsg, origin = _frame()
    res, _ = generate_markings(
        [{"centerline": _LINE, "lanes": 4, "width": 25.6, "median": False}],
        epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    classes = {r["class"] for r in res}
    assert classes == {"marking_yellow", "marking_white"}
    assert sum(r["class"] == "marking_yellow" for r in res) >= 1
    assert sum(r["class"] == "marking_white" for r in res) > 2   # 점선 대시 다수


def test_marking_z_is_terrain_plus_offset():
    epsg, origin = _frame()
    res, _ = generate_markings(
        [{"centerline": _LINE, "lanes": 4, "width": 25.6, "median": False}],
        epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    zs = np.concatenate([r["mesh"].vertices[:, 2] for r in res])
    assert np.allclose(zs, 50.0 + DRAPE_OFFSET_M + 0.02)


def test_marking_within_carriageway():
    epsg, origin = _frame()
    from terrain_engine.project import project_xy
    res, _ = generate_markings(
        [{"centerline": _LINE, "lanes": 4, "width": 25.6, "median": False}],
        epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    cy = project_xy(np.array([_LINE[0][0]]), np.array([_LINE[0][1]]), epsg, origin)[1][0]
    ys = np.concatenate([r["mesh"].vertices[:, 1] for r in res])
    assert np.abs(ys - cy).max() < 6.5 + 0.2    # cw/2=6.5 (min(4*3.25,25.6)=13) + 리본여유
