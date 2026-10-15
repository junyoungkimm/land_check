import os

import ezdxf
import numpy as np
import pytest
import trimesh
from terrain_engine import BBoxOutsideDemError, Options, Report, convert
from tests.conftest import BBOX


def test_convert_end_to_end(synthetic_dem, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=40)
    report = convert(synthetic_dem, BBOX, opt)

    assert isinstance(report, Report)
    # Report 수치 (스펙 §1 반환 계약)
    assert report.n_points == 40 * 40
    assert report.n_triangles > 0
    assert report.n_contours > 0
    assert report.epsg == 5186          # 남산 → 중부 belt
    assert report.scale_error_pct < 0.1
    assert report.unit_ok is True
    assert report.passed is True
    assert report.warnings == []

    # 4개 파일 생성 + 재로드 무결성 (스펙 §4)
    assert set(report.files) == {"obj", "stl", "mesh_dxf", "contour_dxf"}
    for p in report.files.values():
        assert os.path.exists(p)
    # obj는 선 정리(n-gon 병합)로 삼각형 수가 같거나 줄어든다(설계 의도) — stl은 그대로
    # 삼각형이라 n_triangles와 정확히 일치, bbox로 obj 쪽 기하 손실 없음을 함께 확인.
    # facemerge 평면성 게이트로 곡면 지형이 평탄화되지 않으므로 bbox는 (float 왕복 오차
    # 수준으로) 정확히 보존된다 — 느슨한 Z 허용오차 불필요.
    stl_mesh = trimesh.load(report.files["stl"])
    assert len(stl_mesh.faces) == report.n_triangles
    obj_mesh = trimesh.load(report.files["obj"])
    assert len(obj_mesh.faces) <= report.n_triangles
    assert np.allclose(obj_mesh.bounds, stl_mesh.bounds)
    mdoc = ezdxf.readfile(report.files["mesh_dxf"])
    assert mdoc.header["$INSUNITS"] == 6
    cdoc = ezdxf.readfile(report.files["contour_dxf"])
    polys = [e for e in cdoc.modelspace() if e.dxftype() == "LWPOLYLINE"]
    assert len(polys) == report.n_contours


def test_convert_formats_subset_skips_contour(synthetic_dem, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=30, formats=("obj", "stl"))
    report = convert(synthetic_dem, BBOX, opt)
    assert set(report.files) == {"obj", "stl"}
    assert report.n_contours == 0


def test_convert_collects_source_warnings(synthetic_dem_with_hole, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=30)
    report = convert(synthetic_dem_with_hole, BBOX, opt)
    assert report.passed is True
    assert any("NoData" in w for w in report.warnings)


def test_convert_bbox_outside_dem_raises(synthetic_dem, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=20)
    with pytest.raises(BBoxOutsideDemError):
        convert(synthetic_dem, (10.0, 10.0, 10.01, 10.01), opt)


from tests.conftest import SYN_BUILDINGS, SYN_CADASTRE, SYN_LANDCOVER


def test_convert_with_layers(synthetic_dem, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=40,
                  formats=("obj", "stl", "mesh_dxf", "contour_dxf", "siteplan_dxf"))
    report = convert(synthetic_dem, BBOX, opt,
                     buildings=SYN_BUILDINGS, cadastre=SYN_CADASTRE)
    assert report.n_buildings == 3
    assert report.n_parcels == 2
    assert report.n_buildings_assumed == 1        # 높이 없는 건물 1개
    # n_triangles는 지형 삼각형만 — 건물·지적이 섞이면 안 됨(레이어 없는 변환과 동일)
    plain = convert(synthetic_dem, BBOX,
                    Options(out_dir=str(tmp_path / "plain"), grid=40))
    assert report.n_triangles == plain.n_triangles
    assert report.n_triangles > 0
    assert "siteplan_dxf" in report.files
    # 건물이 지형 위에 앉았는지 (mesh_dxf BUILDING 레이어 존재)
    doc = ezdxf.readfile(report.files["mesh_dxf"])
    layers = {ly.dxf.name for ly in doc.layers}
    assert {"TERRAIN", "BUILDING", "CADASTRE"} <= layers


def test_convert_backward_compat_no_layers(synthetic_dem, tmp_path):
    """건물·지적 미지정 → 기존 지형 전용 경로 그대로."""
    opt = Options(out_dir=str(tmp_path), grid=40)
    report = convert(synthetic_dem, BBOX, opt)
    assert set(report.files) == {"obj", "stl", "mesh_dxf", "contour_dxf"}
    assert report.n_buildings == 0 and report.n_parcels == 0
    # obj는 n-gon 병합(선 정리)으로 삼각형 수가 줄 수 있다 — bbox로 손실 없음만 확인
    # (평면성 게이트로 곡면 평탄화가 없어 bbox 정확 보존 — test_convert_end_to_end 참고)
    obj_mesh = trimesh.load(report.files["obj"])
    stl_mesh = trimesh.load(report.files["stl"])
    assert len(obj_mesh.faces) <= report.n_triangles
    assert np.allclose(obj_mesh.bounds, stl_mesh.bounds)


def test_convert_with_landcover(synthetic_dem, tmp_path):
    """road는 드레이프로 라우팅, green은 삼각형 분류."""
    opt = Options(out_dir=str(tmp_path), grid=40, densify_m=50.0,   # 큰 링 빠르게
                  formats=("obj", "mesh_dxf"))
    r = convert(synthetic_dem, BBOX, opt,
                buildings=SYN_BUILDINGS, landcover=SYN_LANDCOVER)
    assert r.n_pavement_polys == 1                # road 링 1개 드레이프
    assert r.n_landcover_polys == 1               # green만 분류
    # 라우팅은 지형 삼각형 수를 바꾸지 않는다
    plain = convert(synthetic_dem, BBOX, Options(out_dir=str(tmp_path / "p"), grid=40))
    assert r.n_triangles == plain.n_triangles
    sc = trimesh.load(r.files["obj"])
    assert isinstance(sc, trimesh.Scene)
    assert "ROAD" in sc.geometry                  # 드레이프 도로
    assert any(n.startswith("TERRAIN_GREEN") for n in sc.geometry)


def test_convert_sidewalk_end_to_end(synthetic_dem, tmp_path):
    """sidewalk가 convert 라우팅→드레이프→export 전체를 통과해 SIDEWALK 지오메트리로 나온다."""
    opt = Options(out_dir=str(tmp_path), grid=40, densify_m=50.0,
                  formats=("obj", "mesh_dxf"))
    sidewalk = [{"class": "sidewalk",
                 "rings": [[(126.9800, 37.5450), (126.9880, 37.5450),
                            (126.9880, 37.5560), (126.9800, 37.5560)]]}]
    r = convert(synthetic_dem, BBOX, opt, landcover=sidewalk)
    assert r.n_pavement_polys == 1                 # 드레이프로 라우팅됨
    sc = trimesh.load(r.files["obj"])
    assert "SIDEWALK" in sc.geometry               # 크리스프 드레이프 면


def test_convert_flatten_produces_flat_terrain(synthetic_dem, tmp_path):
    """flatten=True → 지형 대지가 평평(정점 z 단일값). 실무자 '대지는 평평하게'."""
    flat = convert(synthetic_dem, BBOX,
                   Options(out_dir=str(tmp_path / "f"), grid=40, formats=("obj",),
                           flatten=True))
    real = convert(synthetic_dem, BBOX,
                   Options(out_dir=str(tmp_path / "r"), grid=40, formats=("obj",)))
    fz = trimesh.load(flat.files["obj"]).vertices[:, 2]
    rz = trimesh.load(real.files["obj"]).vertices[:, 2]
    assert np.ptp(fz) < 1e-6                        # 평탄: z 범위 ≈ 0
    assert np.ptp(rz) > 100.0                       # 실제: 가우시안 언덕(50~250m)
    assert flat.n_triangles == real.n_triangles     # xy 삼각분할 불변(z만 변경)


def _all_z(path):
    """obj 재로드 z좌표 전체 — 선 정리(n-gon 라이터) 이후 TERRAIN/BUILDING은 무채색이어도
    별도 그룹(Scene)으로 남는다(skp·3ds와 대칭 — "재질 없으면 합쳐짐"이던 예전 관례 폐기).
    단일 Trimesh든 Scene이든 모든 지오메트리의 z를 모아 비교."""
    m = trimesh.load(path)
    if hasattr(m, "geometry"):
        return np.concatenate([g.vertices[:, 2] for g in m.geometry.values()])
    return m.vertices[:, 2]


def test_convert_flatten_keeps_building_height(synthetic_dem, tmp_path):
    """flatten=True라도 건물은 높이 유지(평평한 대지 위로 압출). 지형만 눕힌다."""
    opt = Options(out_dir=str(tmp_path), grid=40, formats=("obj",), flatten=True)
    r = convert(synthetic_dem, BBOX, opt, buildings=SYN_BUILDINGS)
    z = _all_z(r.files["obj"])                       # 지형(평평)+건물 전체 z
    bare = convert(synthetic_dem, BBOX,
                   Options(out_dir=str(tmp_path / "b"), grid=40, formats=("obj",),
                           flatten=True))            # 건물 없는 평탄 대지
    # 평탄 대지는 z≈0, 건물 있으면 그 위로 솟아 z 범위 = 건물 높이대(200m 언덕 아님)
    assert np.ptp(_all_z(bare.files["obj"])) < 1e-6
    assert 3.0 < np.ptp(z) < 60.0                    # 건물 높이만큼만(≥1층, 언덕 아님)


def test_convert_flatten_suppresses_contours(synthetic_dem, tmp_path):
    """flatten=True → 등고선 자동 0개(zmin==zmax). 2D 높이 표시가 함께 꺼진다."""
    flat = convert(synthetic_dem, BBOX,
                   Options(out_dir=str(tmp_path / "f"), grid=40,
                           formats=("obj", "contour_dxf"), flatten=True))
    real = convert(synthetic_dem, BBOX,
                   Options(out_dir=str(tmp_path / "r"), grid=40,
                           formats=("obj", "contour_dxf")))
    assert flat.n_contours == 0
    assert real.n_contours > 0                      # 대조: 실제 지형은 등고선 생성


def test_convert_landcover_skips_non_dict_items(synthetic_dem, tmp_path):
    """피복 리스트에 dict 아닌 항목이 섞여도 convert 중단 없이 스킵+경고(격리 철학) — A4."""
    opt = Options(out_dir=str(tmp_path), grid=40, densify_m=50.0,
                  formats=("obj", "mesh_dxf"))
    dirty = SYN_LANDCOVER + ["쓰레기", None]        # dict 아닌 항목 2개
    r = convert(synthetic_dem, BBOX, opt,
                buildings=SYN_BUILDINGS, landcover=dirty)
    assert r.n_pavement_polys == 1                 # 정상 항목은 그대로 처리
    assert r.n_landcover_polys == 1
    assert any("dict 아님" in w for w in r.warnings)
    doc = ezdxf.readfile(r.files["mesh_dxf"])
    layers = {ly.dxf.name for ly in doc.layers}
    assert {"ROAD", "TERRAIN_GREEN", "BUILDING"} <= layers
    assert "TERRAIN_ROAD" not in layers           # road는 분류에서 빠짐


def test_convert_landcover_off_by_default(synthetic_dem, tmp_path):
    r = convert(synthetic_dem, BBOX, Options(out_dir=str(tmp_path), grid=30))
    assert r.n_landcover_polys == 0 and r.landcover_coverage == 0.0


def test_convert_texture_requires_landcover(synthetic_dem, tmp_path):
    from terrain_engine import Options, convert
    opt = Options(out_dir=str(tmp_path), formats=("obj",), texture=True)
    with pytest.raises(ValueError, match="landcover"):
        convert(synthetic_dem, BBOX, opt)


def test_convert_pavement_off_by_default(synthetic_dem, tmp_path):
    r = convert(synthetic_dem, BBOX, Options(out_dir=str(tmp_path), grid=30))
    assert r.n_pavement_polys == 0


def test_convert_roads_produce_markings(tmp_path):
    """roads= 주면 마킹이 pavements로 합류해 obj에 MARKING_* 생성·Report 카운트."""
    import rasterio
    from rasterio.transform import from_bounds
    bbox = (126.986, 37.5500, 126.990, 37.5520)
    dem = str(tmp_path / "dem.tif")
    Z = np.full((40, 40), 50.0, dtype="float32")
    tr = from_bounds(*bbox, 40, 40)
    with rasterio.open(dem, "w", driver="GTiff", height=40, width=40, count=1,
                       dtype="float32", crs="EPSG:4326", transform=tr) as ds:
        ds.write(Z, 1)
    roads = [{"centerline": [(126.9865, 37.5510), (126.9895, 37.5510)],
              "lanes": 4, "width": 25.6, "median": False}]
    opt = Options(out_dir=str(tmp_path / "out"), grid=40, formats=("obj",))
    r = convert(dem, bbox, opt, roads=roads)
    assert r.n_marking_polys > 0
    import trimesh
    sc = trimesh.load(r.files["obj"])
    assert any(n.startswith("MARKING_") for n in sc.geometry)


def test_convert_flat_slabs_base_aligned(synthetic_dem, tmp_path):
    """flat_slabs: 슬래브가 지형 바닥·건물과 같은 기준면(≈0)에 앉는다 — 40m 뜨지 않음."""
    opt = Options(out_dir=str(tmp_path), grid=40, densify_m=50.0,
                  formats=("obj",), flat_slabs=True)
    r = convert(synthetic_dem, BBOX, opt,
                buildings=SYN_BUILDINGS, landcover=SYN_LANDCOVER)
    sc = trimesh.load(r.files["obj"])
    terr_z = sc.geometry["TERRAIN"].vertices[:, 2].min()
    road_z = sc.geometry["ROAD"].vertices[:, 2].min()
    bld_z = min(g.vertices[:, 2].min() for n, g in sc.geometry.items()
                if n.startswith("BUILDING"))
    assert abs(road_z - terr_z) < 1.0     # 슬래브가 지형 바닥에 앉음(40m 안 뜸)
    assert abs(bld_z - terr_z) < 1.0      # 건물도 같은 바닥


def test_convert_flat_slabs_geometry(synthetic_dem, tmp_path):
    """flat_slabs=True → 지형 삼각메쉬 대신 클래스 슬래브 + 평평 바닥 quad."""
    import trimesh
    opt = Options(out_dir=str(tmp_path), grid=40, densify_m=50.0,
                  formats=("obj",), flat_slabs=True)
    r = convert(synthetic_dem, BBOX, opt,
                buildings=SYN_BUILDINGS, landcover=SYN_LANDCOVER)
    sc = trimesh.load(r.files["obj"])
    names = set(sc.geometry) if isinstance(sc, trimesh.Scene) else set()
    assert "ROAD" in names
    assert any(n.startswith("BUILDING") for n in names)
    assert r.n_points <= 8          # 평평 바닥 quad(4정점), 200x200 삼각메쉬 아님


# --- 자동 지형 선택 (auto_terrain → relief 모듈로 도심=flat / 산=draped 자동) ---

def _write_flat_dem(path, z=50.0):
    """고도 일정(평지) 합성 GeoTIFF — auto_terrain flat 판정용."""
    import rasterio
    from rasterio.transform import from_bounds
    from tests.conftest import DEM_EAST, DEM_NORTH, DEM_SOUTH, DEM_WEST
    W = H = 200
    arr = np.full((H, W), float(z))
    tr = from_bounds(DEM_WEST, DEM_SOUTH, DEM_EAST, DEM_NORTH, W, H)
    with rasterio.open(path, "w", driver="GTiff", height=H, width=W, count=1,
                       dtype="float64", crs="EPSG:4326", transform=tr,
                       nodata=-9999.0) as ds:
        ds.write(arr, 1)
    return str(path)


def test_convert_auto_terrain_flat_region(tmp_path):
    """평지 DEM + auto_terrain → terrain_mode='flat' (z 평탄 → 등고선 0)."""
    dem = _write_flat_dem(tmp_path / "flat.tif")
    opt = Options(out_dir=str(tmp_path), grid=40, auto_terrain=True)
    r = convert(dem, BBOX, opt)
    assert r.terrain_mode == "flat"
    assert r.n_contours == 0


def test_convert_auto_terrain_hilly_region(synthetic_dem, tmp_path):
    """언덕 DEM(50~250m) + auto_terrain → terrain_mode='draped' (실제 지형·등고선 생성)."""
    opt = Options(out_dir=str(tmp_path), grid=40, auto_terrain=True)
    r = convert(synthetic_dem, BBOX, opt)
    assert r.terrain_mode == "draped"
    assert r.n_contours > 0
    assert r.terrain_relief_m > 1.0       # 기복 지표 기록됨


def test_convert_terrain_mode_recorded_without_auto(synthetic_dem, tmp_path):
    """auto_terrain off여도 terrain_mode에 명시 모드 기록(기본=draped)."""
    opt = Options(out_dir=str(tmp_path), grid=40)
    r = convert(synthetic_dem, BBOX, opt)
    assert r.terrain_mode == "draped"


def test_convert_roads_adds_centerline_3d_and_siteplan(synthetic_dem, tmp_path):
    import ezdxf, trimesh
    from terrain_engine import Options, convert
    from tests.conftest import BBOX
    road = {"centerline": [(126.986, 37.5505), (126.990, 37.5505)],
            "lanes": 2, "width": 7.0}
    opt = Options(out_dir=str(tmp_path), grid=40,
                  formats=("obj", "siteplan_dxf"))
    report = convert(synthetic_dem, BBOX, opt, roads=[road])
    assert report.n_road_centerlines >= 1
    # 3D: obj에 ROAD_CENTERLINE 오브젝트
    text = open(report.files["obj"]).read()
    assert "\no ROAD_CENTERLINE" in text or text.startswith("o ROAD_CENTERLINE")
    # 2D: siteplan에 ROAD_CENTERLINE 레이어 단일선
    doc = ezdxf.readfile(report.files["siteplan_dxf"])
    cl = [e for e in doc.modelspace() if e.dxf.layer == "ROAD_CENTERLINE"]
    assert len(cl) >= 1


def test_convert_no_roads_no_centerline(synthetic_dem, tmp_path):
    from terrain_engine import Options, convert
    from tests.conftest import BBOX
    opt = Options(out_dir=str(tmp_path), grid=40, formats=("obj", "siteplan_dxf"))
    report = convert(synthetic_dem, BBOX, opt)
    assert report.n_road_centerlines == 0
