import numpy as np
from terrain_engine.building import extrude_buildings
from tests.conftest import SYN_BUILDINGS


def _flat_elev(z=50.0):
    return lambda lon, lat: z


def test_extrude_counts_and_footprint():
    res, warns = extrude_buildings(SYN_BUILDINGS, 5186, (0.0, 0.0),
                                   _flat_elev(), floor_height=3.3, default_levels=3)
    assert len(res) == 3 and warns == []
    for r in res:
        assert r["mesh"].is_watertight
        assert len(r["footprint_2d"]) >= 4      # 2D 풋프린트 반환
        assert r["holes_2d"] == []


def test_height_priority():
    res, _ = extrude_buildings(SYN_BUILDINGS, 5186, (0.0, 0.0),
                               _flat_elev(50.0), floor_height=3.3, default_levels=3)
    def zh(m):  # 높이 = z범위
        return m.vertices[:, 2].max() - m.vertices[:, 2].min()
    assert np.isclose(zh(res[0]["mesh"]), 4 * 3.3)     # levels=4
    assert np.isclose(zh(res[1]["mesh"]), 12.0)        # height 우선
    assert np.isclose(zh(res[2]["mesh"]), 3 * 3.3)     # default_levels=3
    assert res[0]["assumed"] is False and res[2]["assumed"] is True


def test_base_is_min_terrain_under_footprint():
    # 남→북 고도 40→80 (lat 37.545~37.556). 건물0은 lat 37.549~37.550
    elev = lambda lon, lat: 40.0 + (lat - 37.545) / (37.556 - 37.545) * 40.0
    res, _ = extrude_buildings([SYN_BUILDINGS[0]], 5186, (0.0, 0.0),
                               elev, floor_height=3.3, default_levels=3)
    base = res[0]["mesh"].vertices[:, 2].min()
    expected = min(elev(p[0], p[1]) for p in SYN_BUILDINGS[0]["footprint"])
    assert np.isclose(base, expected)


def test_bad_building_isolated_from_batch():
    good = SYN_BUILDINGS[0]
    bad = {"footprint": [(126.986, 37.549), (126.987, 37.549),
                         (126.987, 37.550), (126.986, 37.550)],
           "holes": [[(float("nan"), 37.5495), (126.9865, 37.5495),
                      (126.9865, 37.5496)]]}          # NaN 좌표 홀 → 예외 유발
    res, warns = extrude_buildings([good, bad], 5186, (0.0, 0.0),
                                   _flat_elev(), floor_height=3.3, default_levels=3)
    assert len(res) == 1                              # 정상 건물은 살아남음
    assert any("실패" in w or "비정상" in w for w in warns)
