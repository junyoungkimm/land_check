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


def test_marking_dashes_survive_clipbox():
    """★회귀(리뷰 CRITICAL): clipbox를 넘겨도 점선 차로경계 리본이 살아남는다.

    conform_ring_to_terrain의 클립-후 면적 가드가 min_area 대신 1.0을 하드코딩하면
    0.45㎡짜리 대시 리본이 전멸(273→3)했었다. convert는 항상 clipbox를 넘기므로
    실제 산출물에 점선이 하나도 없었음. clip이 중심선을 완전 포함해도 검증.
    """
    from terrain_engine.project import project_xy
    epsg, origin = _frame()
    road = [{"centerline": _LINE, "lanes": 8, "width": 33.0, "median": False}]
    no_clip, _ = generate_markings(road, epsg, origin, lambda a, b: 50.0, 5.0)
    xs, ys = project_xy(np.array([126.985, 126.991]),
                        np.array([37.549, 37.552]), epsg, origin)
    clip = (xs.min(), ys.min(), xs.max(), ys.max())   # 중심선 완전 포함
    with_clip, _ = generate_markings(road, epsg, origin, lambda a, b: 50.0, 5.0,
                                     clipbox=clip)
    n_white = lambda res: sum(r["class"] == "marking_white" for r in res)
    assert n_white(no_clip) > 10                       # 점선 대시 다수
    assert n_white(with_clip) > 10, "clipbox가 점선 대시를 전멸시킴(CRITICAL 회귀)"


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


def test_marking_lines_count_by_lanes():
    """_marking_lines 구조: 4차로=중앙1+가장자리2+경계2=5, 8차로=1+2+6=9. 점선은 경계만."""
    from shapely.geometry import LineString
    from terrain_engine.marking import _marking_lines
    cl = LineString([(0.0, 0.0), (100.0, 0.0)])
    s4 = _marking_lines(cl, 4, 13.0)
    s8 = _marking_lines(cl, 8, 26.0)
    assert len(s4) == 5 and len(s8) == 9
    assert sum(c == "marking_yellow" for _, c, _ in s4) == 1     # 중앙선만 노랑
    assert sum(d for _, _, d in s4) == 2                         # 4차로 차로경계(점선) 2
    assert sum(d for _, _, d in s8) == 6                         # 8차로 차로경계(점선) 6


def test_marking_width_cap_binds_when_road_narrow():
    """도로폭 < 차로수×3.25면 차도폭=도로폭으로 캡 — 가장자리선이 좁은 폭 안(보도 미침범)."""
    from terrain_engine.project import project_xy
    epsg, origin = _frame()
    # 4차로인데 width=10 (4×3.25=13보다 좁음) → cw=10, 가장자리 ±5
    res, _ = generate_markings(
        [{"centerline": _LINE, "lanes": 4, "width": 10.0, "median": False}],
        epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    cy = project_xy(np.array([_LINE[0][0]]), np.array([_LINE[0][1]]), epsg, origin)[1][0]
    ys = np.concatenate([r["mesh"].vertices[:, 1] for r in res])
    assert np.abs(ys - cy).max() < 5.0 + 0.2    # cw/2=5 (13 아님 — 캡 작동)


def test_marking_dash_length_and_count():
    """점선 대시: 각 조각 길이 ≈ DASH_M, 개수 ≈ 길이/(DASH+GAP)."""
    from shapely.geometry import LineString
    from terrain_engine.marking import _dash_segments, DASH_M, GAP_M
    line = LineString([(0.0, 0.0), (80.0, 0.0)])
    segs = _dash_segments(line)
    assert abs(len(segs) - 80.0 / (DASH_M + GAP_M)) <= 1
    assert all(abs(s.length - DASH_M) < 0.3 for s in segs[:-1])  # 마지막은 잘릴 수 있어 제외


def test_marking_curved_centerline_produces_markings():
    """곡선 중심선도 마킹 생성 — offset_curve MultiLineString/substring 크래시 없음(리뷰 방어)."""
    epsg, origin = _frame()
    th = np.linspace(0, 1, 20)
    curve = [(126.986 + 0.004 * t, 37.5505 + 0.001 * float(np.sin(t * 6))) for t in th]
    res, warns = generate_markings(
        [{"centerline": curve, "lanes": 4, "width": 25.6, "median": False}],
        epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    assert len(res) > 0                          # 곡선에서도 마킹 생성(크래시 없음)


def test_project_centerlines_projects_and_clips():
    from terrain_engine.marking import project_centerlines
    epsg, origin = _frame()
    roads = [{"centerline": _LINE, "lanes": 2, "width": 7.0},
             {"centerline": [(126.5, 37.5), (126.6, 37.5)], "lanes": 2, "width": 7.0}]
    from terrain_engine.project import project_xy
    xs, ys = project_xy(np.array([126.985, 126.991]),
                        np.array([37.549, 37.552]), epsg, origin)
    clip = (xs.min(), ys.min(), xs.max(), ys.max())          # _LINE만 포함
    polys = project_centerlines(roads, epsg, origin, clipbox=clip)
    assert len(polys) == 1                                   # bbox 밖 도로는 제외
    assert all(len(p) >= 2 for p in polys)
    assert all(len(pt) == 2 for pt in polys[0])              # (x,y) 2D


def test_project_centerlines_skips_short():
    from terrain_engine.marking import project_centerlines
    epsg, origin = _frame()
    roads = [{"centerline": [(126.986, 37.5505)], "lanes": 2}]  # 1점
    assert project_centerlines(roads, epsg, origin) == []


def test_generate_centerlines_all_lanes_including_narrow():
    """마킹과 달리 차로수 게이트 없음 — 1차로(골목)도 중심선 리본 생성."""
    from terrain_engine.marking import generate_centerlines
    epsg, origin = _frame()
    roads = [{"centerline": _LINE, "lanes": 1, "width": 3.0},
             {"centerline": _LINE, "lanes": 4, "width": 25.6}]
    res, warns = generate_centerlines(roads, epsg, origin,
                                      lambda lo, la: 50.0, densify_m=5.0)
    assert len(res) == 2                                     # 1차로도 포함
    assert all(r["class"] == "road_centerline" for r in res)
    assert all(r["mesh"].faces.shape[0] > 0 for r in res)


def test_generate_centerlines_z_is_terrain_plus_offset():
    from terrain_engine.marking import generate_centerlines, CENTERLINE_LIFT_M, MARKING_OFFSET_M
    from terrain_engine.pavement import DRAPE_OFFSET_M
    epsg, origin = _frame()
    res, _ = generate_centerlines([{"centerline": _LINE, "lanes": 2, "width": 7.0}],
                                  epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    zs = np.concatenate([r["mesh"].vertices[:, 2] for r in res])
    assert np.allclose(zs, 50.0 + DRAPE_OFFSET_M + MARKING_OFFSET_M + CENTERLINE_LIFT_M)


def test_generate_centerlines_isolates_failure():
    """한 도로 드레이프 실패가 convert를 죽이지 않음(경고로 격리)."""
    from terrain_engine import marking as m
    epsg, origin = _frame()
    def boom(lo, la):
        raise RuntimeError("drape fail")
    res, warns = m.generate_centerlines([{"centerline": _LINE, "lanes": 2}],
                                        epsg, origin, boom, densify_m=5.0)
    assert res == [] and len(warns) >= 1


def test_linestring_coords_handles_geometrycollection():
    """clip 교집합이 GeometryCollection(LineString+Point)일 때 LineString만 유지(2D 드롭 방지)."""
    from shapely.geometry import box, LineString
    from terrain_engine.marking import _linestring_coords
    gc = LineString([(5, 5), (20, 20), (10, 0)]).intersection(box(0, 0, 10, 10))
    assert gc.geom_type == "GeometryCollection"      # 전제(LineString + Point)
    coords = _linestring_coords(gc)
    assert len(coords) == 1                           # Point 제외, LineString만
    assert coords[0] == [(5.0, 5.0), (10.0, 10.0)]


def test_linestring_coords_plain_and_multi():
    from shapely.geometry import LineString, MultiLineString
    from terrain_engine.marking import _linestring_coords
    assert _linestring_coords(LineString([(0, 0), (1, 1)])) == [[(0.0, 0.0), (1.0, 1.0)]]
    ml = MultiLineString([[(0, 0), (1, 0)], [(2, 2), (3, 2)]])
    assert len(_linestring_coords(ml)) == 2
