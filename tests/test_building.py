import numpy as np
from shapely.geometry import Polygon
from terrain_engine.building import extrude_buildings
from terrain_engine.project import project_xy
from tests.conftest import SYN_BUILDINGS


def _flat_elev(z=50.0):
    return lambda lon, lat: z


def _meter_bbox(footprint, epsg=5186, origin=(0.0, 0.0)):
    xs, ys = project_xy([p[0] for p in footprint], [p[1] for p in footprint], epsg, origin)
    return float(min(xs)), float(min(ys)), float(max(xs)), float(max(ys))


def test_clipbox_cuts_straddling_building():
    # 경계에 걸친 건물은 clipbox로 '자르기'(반쪽 상자) — 지형 밖으로 안 삐짐
    b = SYN_BUILDINGS[0]
    minx, miny, maxx, maxy = _meter_bbox(b["footprint"])
    midx = (minx + maxx) / 2
    clipbox = (minx, miny, midx, maxy)          # 왼쪽 절반만 유효
    full, _ = extrude_buildings([b], 5186, (0.0, 0.0), _flat_elev(), 3.3, 3)
    res, _ = extrude_buildings([b], 5186, (0.0, 0.0), _flat_elev(), 3.3, 3, clipbox=clipbox)
    assert len(res) == 1
    r = res[0]
    assert r["mesh"].is_watertight                               # 자른 뒤에도 watertight
    assert max(x for x, _ in r["footprint_2d"]) <= midx + 1e-6   # clipbox 안에 머묾
    clipped_area = Polygon(r["footprint_2d"]).area
    full_area = Polygon(full[0]["footprint_2d"]).area
    assert np.isclose(clipped_area, full_area / 2, rtol=0.02)    # 면적 ≈ 절반


def test_clipbox_drops_fully_outside_building():
    # clipbox 완전 밖 건물은 드롭(빈 결과)
    b = SYN_BUILDINGS[0]
    minx, miny, maxx, maxy = _meter_bbox(b["footprint"])
    far = (maxx + 1000.0, maxy + 1000.0, maxx + 1010.0, maxy + 1010.0)
    res, warns = extrude_buildings([b], 5186, (0.0, 0.0), _flat_elev(), 3.3, 3, clipbox=far)
    assert res == []
    assert any("클립" in w or "범위" in w for w in warns)


def test_clipbox_none_keeps_full_building():
    # clipbox 미지정(기본 None) → 기존 동작 불변(온전한 건물)
    b = SYN_BUILDINGS[0]
    base, _ = extrude_buildings([b], 5186, (0.0, 0.0), _flat_elev(), 3.3, 3)
    withn, _ = extrude_buildings([b], 5186, (0.0, 0.0), _flat_elev(), 3.3, 3, clipbox=None)
    assert np.isclose(Polygon(base[0]["footprint_2d"]).area,
                      Polygon(withn[0]["footprint_2d"]).area)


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


def test_invalid_footprint_skipped():
    bad = [{"footprint": [(126.986, 37.549), (126.987, 37.550),
                          (126.987, 37.549), (126.986, 37.550)]}]  # bowtie
    res, warns = extrude_buildings(bad, 5186, (0.0, 0.0),
                                   _flat_elev(), 3.3, 3)
    # buffer(0) 복구 후 유효하면 통과, 아니면 스킵 — 크래시 없이 처리
    assert isinstance(res, list) and isinstance(warns, list)


def test_too_few_points_skipped():
    res, warns = extrude_buildings([{"footprint": [(126.986, 37.549), (126.987, 37.549)]}],
                                   5186, (0.0, 0.0), _flat_elev(), 3.3, 3)
    assert res == [] and any("3점" in w for w in warns)


def test_courtyard_hole_preserved():
    # 30m 외곽 + 10m 중정 → 부피 = (외곽-중정)×높이
    shell = [(126.986, 37.549), (126.9863, 37.549),
             (126.9863, 37.5492), (126.986, 37.5492)]
    hole = [(126.9861, 37.5491), (126.9862, 37.5491),
            (126.9862, 37.54915), (126.9861, 37.54915)]
    res, _ = extrude_buildings([{"footprint": shell, "holes": [hole], "height": 5.0}],
                               5186, (0.0, 0.0), _flat_elev(), 3.3, 3)
    assert len(res) == 1
    assert len(res[0]["holes_2d"]) == 1        # 중정 보존
    assert res[0]["mesh"].is_watertight
