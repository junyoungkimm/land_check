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


def test_drape_sidewalk_routes_to_drape():
    """sidewalk도 DRAPED — 도로처럼 크리스프 드레이프 면(NGII 보도 대비 스캐폴딩)."""
    epsg, origin = _frame()
    res, warns = drape_pavement(
        [{"class": "sidewalk", "rings": [STRIP]}], epsg, origin, _hill, densify_m=5.0)
    assert len(res) == 1 and res[0]["class"] == "sidewalk"


def test_drape_smooth_runs_and_preserves_area():
    """smooth_deg>0 선형 스무딩이 드레이프를 깨지 않고 면적 보존(완만만 라운딩·코너 보존)."""
    epsg, origin = _frame()
    ring = [(126.986, 37.550), (126.9868, 37.5501), (126.9876, 37.550),
            (126.988, 37.5506), (126.988, 37.551), (126.986, 37.551)]
    lc = [{"class": "road", "rings": [ring]}]
    base, _ = drape_pavement(lc, epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    sm, _ = drape_pavement(lc, epsg, origin, lambda lo, la: 50.0,
                           densify_m=5.0, smooth_deg=40.0)
    assert len(base) == 1 and len(sm) == 1              # 스무딩해도 면 생성
    a0, a1 = base[0]["mesh"].area, sm[0]["mesh"].area
    assert abs(a1 - a0) / a0 < 0.12                     # 면적 크게 안 변함(코너 보존)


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


# 도로 안에 완전히 들어간 인도(실무자 '도로 안에 인도 포함' = 계림동 73% 겹침 재현)
_ROAD_BIG = [(126.986, 37.5500), (126.990, 37.5500),
             (126.990, 37.5515), (126.986, 37.5515)]
_SIDE_IN = [(126.9872, 37.5505), (126.9888, 37.5505),
            (126.9888, 37.5510), (126.9872, 37.5510)]


def test_drape_sidewalk_carves_overlapping_road():
    """priority 상호클리핑: 인도가 도로 footprint를 파냄(이중 커버 제거).

    실무자 불만 '저 도로 안에 인도가 포함되어있어' — road·sidewalk가 다른 소스라 겹치는데
    드레이프가 priority(sidewalk=-1이 road=0을 이김)를 무시하고 둘 다 같은 z에 면을 얹어
    케이크/z파이팅이 났다. 고치면 도로가 인도만큼 파여 둘이 겹치지 않는다.
    """
    epsg, origin = _frame()
    res, warns = drape_pavement(
        [{"class": "road", "rings": [_ROAD_BIG]},
         {"class": "sidewalk", "rings": [_SIDE_IN]}],
        epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    meshes = {r["class"]: r["mesh"] for r in res}
    assert set(meshes) == {"road", "sidewalk"}
    side_area = _area2d(meshes["sidewalk"])
    res0, _ = drape_pavement([{"class": "road", "rings": [_ROAD_BIG]}],
                             epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    road_full = _area2d(res0[0]["mesh"])
    road_carved = _area2d(meshes["road"])
    assert road_carved < road_full * 0.9                 # 유의미하게 파임
    assert abs((road_full - road_carved) - side_area) < side_area * 0.25   # 파인 만큼 ≈ 인도 면적


def test_drape_sidewalk_lifted_above_road_by_curb():
    """인도는 도로보다 연석(curb) 높이만큼 위로 드레이프 — '도로가 있고 인도가 그 위에'.

    겹치지 않는(떨어진) 도로·인도로 z만 격리 검사.
    """
    from terrain_engine.pavement import CURB_LIFT_M, DRAPE_OFFSET_M
    epsg, origin = _frame()
    road_d = [(126.986, 37.5500), (126.987, 37.5500),
              (126.987, 37.5505), (126.986, 37.5505)]
    side_d = [(126.9895, 37.5510), (126.990, 37.5510),
              (126.990, 37.5515), (126.9895, 37.5515)]
    res, _ = drape_pavement(
        [{"class": "road", "rings": [road_d]},
         {"class": "sidewalk", "rings": [side_d]}],
        epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    meshes = {r["class"]: r["mesh"] for r in res}
    road_z = float(meshes["road"].vertices[:, 2].mean())
    side_z = float(meshes["sidewalk"].vertices[:, 2].mean())
    assert abs(road_z - (50.0 + DRAPE_OFFSET_M)) < 1e-6
    assert abs(side_z - (50.0 + DRAPE_OFFSET_M + CURB_LIFT_M)) < 1e-6
    assert side_z > road_z                               # 인도가 도로 위
    assert abs((side_z - road_z) - 0.14) < 1e-6          # 실무자 확정: 인도 도로보다 140mm 위


def test_drape_isolates_unexpected_exception():
    """elev_fn 예외 등 예기치 못한 오류는 링 단위로 격리(convert 중단 방지) — CRITICAL 리뷰."""
    epsg, origin = _frame()

    def boom(lo, la):
        raise RuntimeError("DEM 샘플 실패")

    res, warns = drape_pavement(
        [{"class": "road", "rings": [SMALL]}], epsg, origin, boom, densify_m=5.0)
    assert res == []                                     # 예외가 전파되지 않고 스킵
    assert len(warns) == 1 and "스킵" in warns[0]


def test_prune_slivers_keeps_long_fat_drops_long_thin():
    """슬리버 가드(#3): '길고 + 얇은' 근공선 삼각형만 배제 — 정상적인 긴(두꺼운) 면 보존.

    과거 최장변 프록시(`Lmax <= 4·densify`)는 폴리곤을 정상적으로 가로지르는 긴 삼각형까지
    떨궈 국소 구멍/빈 면을 냈다. 높이(=2·면적/최장변)까지 함께 봐 실제 퇴화면만 제거한다.
    """
    from terrain_engine.pavement import _prune_slivers
    d = 5.0                                               # Lmax 임계 = 4·d = 20
    P2 = np.array([
        [0.0, 0.0], [40.0, 0.0], [20.0, 30.0],           # A: 최장변 40·높이 30 → 두꺼움(보존)
        [0.0, 50.0], [40.0, 50.0], [20.0, 50.01],        # B: 최장변 40·높이 0.01 → 슬리버(배제)
        [0.0, 60.0], [3.0, 60.0], [1.5, 62.0],           # C: 최장변 ~3.6 → 짧음(보존)
    ])
    faces = np.array([[0, 1, 2], [3, 4, 5], [6, 7, 8]])
    kept = {tuple(f) for f in _prune_slivers(P2, faces, d)}
    assert (0, 1, 2) in kept                             # 긴-두꺼운 정상 면 보존(프록시는 오탈락)
    assert (6, 7, 8) in kept                             # 짧은 정상 면 보존
    assert (3, 4, 5) not in kept                         # 긴-얇은 퇴화 슬리버만 배제


def test_drape_multipolygon_warns_on_dropped_part():
    """자기교차(figure-8) 링 → buffer(0) 2 분리 파트, 최대만 쓰고 폐기 경고 — IMPORTANT 리뷰."""
    from terrain_engine.project import unproject_xy
    epsg, origin = _frame()
    # 미터공간 두 로브가 원점서 교차 → buffer(0)이 2개 분리 파트(각 225㎡)로 분할
    m = [(0, 0), (30, 30), (30, 0), (0, 30),
         (0, 0), (-30, -30), (-30, 0), (0, -30)]
    lo, la = unproject_xy(np.array([p[0] for p in m]),
                          np.array([p[1] for p in m]), epsg, origin)
    fig8 = list(zip(lo, la))
    res, warns = drape_pavement(
        [{"class": "road", "rings": [fig8]}], epsg, origin,
        lambda _lo, _la: 50.0, densify_m=5.0)
    assert len(res) == 1                                 # 최대 파트로 면 생성
    assert any("다중 파트" in w for w in warns)           # 폐기 경고(무경고 폐기 금지)


def test_drape_no_unreferenced_vertices():
    """면 필터(중심점·슬리버) 후 미참조 정점이 남지 않는 불변식 — Minor 리뷰.

    process=False라 정리 없으면 고아 정점이 export(obj/stl)를 부풀림. 오목(L자)은
    중심점 필터가 면을 많이 떨궈 고아가 생기기 쉬운 형상 → 가드로 고정.
    """
    epsg, origin = _frame()
    L = [(126.986, 37.5500), (126.990, 37.5500), (126.990, 37.5505),
         (126.9865, 37.5505), (126.9865, 37.5515), (126.986, 37.5515)]
    res, _ = drape_pavement(
        [{"class": "parking", "rings": [L]}], epsg, origin, _hill, densify_m=5.0)
    m = res[0]["mesh"]
    assert len(np.unique(m.faces)) == len(m.vertices)    # 모든 정점이 면에 참조됨


def test_drape_complex_large_polygon_is_fast():
    """많은 경계정점 + 큰 AABB 폴리곤도 공간인덱스(shapely.prepare)로 빠르게 — 리뷰 #4 성능 가드.

    prepare 없이는 contains가 O(후보점×경계정점)이라 이런 폴리곤 하나에 수 초.
    실데이터(계림동)엔 정점 수천짜리 도로/주차 폴리곤이 있어 convert가 분 단위로 멈췄음.
    """
    import time
    epsg, _, _ = pick_belt(127.0)
    lons = np.linspace(126.95, 127.05, 12); lats = np.linspace(37.50, 37.60, 12)
    LO, LA = np.meshgrid(lons, lats)
    _, _, origin = project_to_local(LO.ravel(), LA.ravel(), epsg)
    # 반경 ~500m, 5000정점 원 폴리곤 — 복잡 경계 + 큰 면(큰 후보 그리드)
    clon, clat = 127.0, 37.55
    th = np.linspace(0, 2 * np.pi, 5000, endpoint=False)
    rlat = 0.0045
    rlon = rlat / math.cos(math.radians(clat))
    ring = [(clon + rlon * math.cos(a), clat + rlat * math.sin(a)) for a in th]
    t0 = time.perf_counter()
    res, warns = drape_pavement([{"class": "parking", "rings": [ring]}],
                                epsg, origin, lambda lo, la: 50.0, densify_m=5.0)
    dt = time.perf_counter() - t0
    assert len(res) == 1 and warns == []
    assert dt < 3.0, f"드레이프 {dt:.1f}s — 공간인덱스(prepare) 회귀 의심"


def test_drape_clips_to_bbox():
    """clipbox를 주면 밖으로 뻗은 폴리곤이 잘려 메시가 clipbox 안에 머문다 — 리뷰 #8."""
    epsg, origin = _frame()
    # BBOX(~1.4km) 좌우로 크게 넘어가는 긴 스트립
    big = [(126.90, 37.5490), (127.10, 37.5490),
           (127.10, 37.5520), (126.90, 37.5520)]
    cxs, cys = project_xy([BBOX[0], BBOX[2]], [BBOX[1], BBOX[3]], epsg, origin)
    clipbox = (float(min(cxs)), float(min(cys)), float(max(cxs)), float(max(cys)))
    res, warns = drape_pavement([{"class": "road", "rings": [big]}], epsg, origin,
                                lambda lo, la: 50.0, densify_m=10.0, clipbox=clipbox)
    assert len(res) == 1
    v = res[0]["mesh"].vertices
    tol = 1e-3   # 위경도 왕복 수치노이즈(~µm) 여유 — 클립 경계는 사실상 정확
    assert v[:, 0].min() >= clipbox[0] - tol and v[:, 0].max() <= clipbox[2] + tol
    assert v[:, 1].min() >= clipbox[1] - tol and v[:, 1].max() <= clipbox[3] + tol


def test_drape_skips_polygon_entirely_outside_clipbox():
    """clipbox 완전 밖 폴리곤은 스킵(+경고) — 리뷰 #8."""
    epsg, origin = _frame()
    far = [(127.20, 37.70), (127.21, 37.70), (127.21, 37.71), (127.20, 37.71)]
    cxs, cys = project_xy([BBOX[0], BBOX[2]], [BBOX[1], BBOX[3]], epsg, origin)
    clipbox = (float(min(cxs)), float(min(cys)), float(max(cxs)), float(max(cys)))
    res, warns = drape_pavement([{"class": "road", "rings": [far]}], epsg, origin,
                                lambda lo, la: 50.0, densify_m=10.0, clipbox=clipbox)
    assert res == [] and len(warns) == 1


def test_conform_ring_to_terrain_min_area_lets_thin_ribbon_through():
    """공유 헬퍼: min_area를 낮추면 <1㎡ 얇은 리본도 순응 면 생성(마킹용)."""
    from terrain_engine.pavement import conform_ring_to_terrain, DRAPE_OFFSET_M
    from terrain_engine.project import unproject_xy
    epsg, origin = _frame()
    # 미터공간 0.15m×4m 리본 → 위경도 링
    corners_m = [(0.0, 0.0), (4.0, 0.0), (4.0, 0.15), (0.0, 0.15), (0.0, 0.0)]
    lo, la = unproject_xy(np.array([c[0] for c in corners_m]),
                          np.array([c[1] for c in corners_m]), epsg, origin)
    ring = list(zip(lo, la))
    m_default, _ = conform_ring_to_terrain(ring, epsg, origin, lambda a, b: 50.0,
                                           5.0, DRAPE_OFFSET_M)          # min_area 기본 1.0
    m_small, _ = conform_ring_to_terrain(ring, epsg, origin, lambda a, b: 50.0,
                                         5.0, DRAPE_OFFSET_M, min_area=0.02)
    assert m_default is None            # 0.6㎡ < 1.0 → 기존 가드가 스킵
    assert m_small is not None          # min_area 낮추면 통과


def test_clean_footprint_carve_and_bbox():
    from terrain_engine.pavement import clean_footprint
    epsg, origin = _frame()
    ring = [(126.986, 37.549), (126.990, 37.549), (126.990, 37.553), (126.986, 37.553)]
    poly, note = clean_footprint(ring, epsg, origin, clipbox=None, min_area=1.0)
    assert poly is not None and poly.geom_type == "Polygon" and poly.area > 1.0
    tiny = [(126.986, 37.549), (126.9860001, 37.549), (126.9860001, 37.5490001)]
    p2, r2 = clean_footprint(tiny, epsg, origin, min_area=1.0)
    assert p2 is None
