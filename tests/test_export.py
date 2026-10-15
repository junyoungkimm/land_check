import json
import os
import subprocess
import sys

import ezdxf
import numpy as np
import pytest
import trimesh
from terrain_engine.export import export_contour_dxf, export_mesh_files
from terrain_engine.mesh import build_mesh


def _small_mesh():
    x = np.linspace(0, 100.0, 5)
    y = np.linspace(0, 80.0, 5)
    Xg, Yg = np.meshgrid(x, y)
    Zg = 10.0 + 0.2 * Xg
    return build_mesh(Xg.ravel(), Yg.ravel(), Zg.ravel())


def test_export_mesh_files_reload(tmp_path):
    m = _small_mesh()
    files = export_mesh_files(m, str(tmp_path), ("obj", "stl", "mesh_dxf"))
    assert set(files) == {"obj", "stl", "mesh_dxf"}
    # 재로드 무결성 (스펙 §4)
    obj = trimesh.load(files["obj"])
    stl = trimesh.load(files["stl"])
    # obj는 n-gon 병합(선 정리)으로 삼각형 수가 같거나 줄어든다(설계 의도) — stl은 그대로.
    # 손실 없음은 아래 bounds 비교(좌표 무결성)로 확인.
    assert len(obj.faces) <= len(m.faces)
    assert len(stl.faces) == len(m.faces)
    doc = ezdxf.readfile(files["mesh_dxf"])
    assert doc.header["$INSUNITS"] == 6  # meters (스펙 §4)
    faces3d = [e for e in doc.modelspace() if e.dxftype() == "3DFACE"]
    assert len(faces3d) == len(m.faces)
    # 좌표 무결성 — 개수만이 아니라 실제 기하가 보존되는지 (스펙 §4)
    assert np.allclose(obj.bounds, m.bounds)
    assert np.allclose(stl.bounds, m.bounds)
    v0 = faces3d[0].dxf.vtx0
    assert any(np.allclose((v0.x, v0.y, v0.z), mv) for mv in m.vertices[m.faces[0]])


def test_export_mesh_files_respects_formats(tmp_path):
    files = export_mesh_files(_small_mesh(), str(tmp_path), ("obj",))
    assert set(files) == {"obj"}


def test_export_contour_dxf_layers_and_elevation(tmp_path):
    contours = [
        {"level": 60.0, "is_major": False, "points": [(0.0, 0.0), (10.0, 5.0), (20.0, 0.0)]},
        {"level": 100.0, "is_major": True, "points": [(0.0, 10.0), (20.0, 10.0)]},
    ]
    path = export_contour_dxf(contours, str(tmp_path))
    doc = ezdxf.readfile(path)
    assert doc.header["$INSUNITS"] == 6
    layer_names = {ly.dxf.name for ly in doc.layers}
    assert {"CONTOUR_MINOR", "CONTOUR_MAJOR"} <= layer_names
    polys = [e for e in doc.modelspace() if e.dxftype() == "LWPOLYLINE"]
    assert len(polys) == 2
    by_layer = {p.dxf.layer: p for p in polys}
    assert by_layer["CONTOUR_MINOR"].dxf.elevation == 60.0
    assert by_layer["CONTOUR_MAJOR"].dxf.elevation == 100.0


import trimesh as _tm
from terrain_engine.export import export_mesh_files as _emf


def _bld(z0=0.0, h=6.0, assumed=False):
    m = _tm.creation.box(extents=[4, 4, h]); m.apply_translation([2, 2, z0 + h / 2])
    return {"mesh": m, "footprint_2d": [(0, 0), (4, 0), (4, 4), (0, 4)],
            "holes_2d": [], "assumed": assumed}


def test_mesh_dxf_layers_buildings_cadastre(tmp_path):
    m = _small_mesh()
    buildings = [_bld(assumed=False), _bld(assumed=True)]
    cadastre = [{"drape_3d": [(0, 0, 10.0), (5, 0, 12.0), (10, 0, 11.0)],
                 "boundary_2d": [(0, 0), (5, 0), (10, 0)], "jibun": "1대"}]
    files = _emf(m, str(tmp_path), ("mesh_dxf",), buildings=buildings, cadastre=cadastre)
    doc = ezdxf.readfile(files["mesh_dxf"])
    layers = {ly.dxf.name for ly in doc.layers}
    assert {"TERRAIN", "BUILDING", "BUILDING_ASSUMED", "CADASTRE"} <= layers
    ms = doc.modelspace()
    f3d = [e for e in ms if e.dxftype() == "3DFACE"]
    assert len(f3d) == len(m.faces) + len(buildings[0]["mesh"].faces) * 2
    p3d = [e for e in ms if e.dxftype() == "POLYLINE"]
    # 지적 3D폴리라인은 varying z 보존
    assert any(len({round(v.dxf.location.z, 1) for v in p.vertices}) > 1 for p in p3d)


def test_mesh_dxf_backward_compat_no_layers(tmp_path):
    """건물·지적 없으면 기존과 동일 — TERRAIN 3DFACE만."""
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("mesh_dxf",))
    doc = ezdxf.readfile(files["mesh_dxf"])
    f3d = [e for e in doc.modelspace() if e.dxftype() == "3DFACE"]
    assert len(f3d) == len(m.faces)


def test_obj_scene_when_buildings(tmp_path):
    """건물 있으면 TERRAIN/BUILDING 오브젝트로 분리 — 선 정리(n-gon 라이터) 이후
    건물은 _class_groups 관례대로 단일 BUILDING 그룹(skp·3ds와 대칭, 개별 BUILDING_0..N 아님)."""
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",), buildings=[_bld(), _bld()])
    txt = open(files["obj"]).read()
    assert "o TERRAIN" in txt and "o BUILDING" in txt   # 오브젝트 분리


def test_obj_plain_when_no_buildings(tmp_path):
    """건물 없으면 plain mesh — 재로드해도 지형 bbox 보존(하위호환).

    n-gon 병합(선 정리) 후에는 삼각형 개수가 더 적은 n-gon 면으로 줄어드는 게 설계 의도라
    재로드 삼각형 개수 1:1 보존은 더 이상 유효한 불변식이 아니다(trimesh obj 리더는 n-gon을
    첫 정점 기준 팬 삼각분할로만 복원 — convex면 정확, concave면 오차 가능: 리더 한계일 뿐
    실제 내보낸 n-gon 경계는 정확함). bbox는 삼각분할 전략과 무관하게 항상 보존된다.
    """
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",))
    obj = trimesh.load(files["obj"])
    assert np.allclose(obj.bounds, m.bounds)


def test_stl_merges_buildings(tmp_path):
    m = _small_mesh()
    b = _bld()
    files = _emf(m, str(tmp_path), ("stl",), buildings=[b])
    stl = trimesh.load(files["stl"])
    assert len(stl.faces) == len(m.faces) + len(b["mesh"].faces)


from terrain_engine.export import export_siteplan_dxf


def test_siteplan_dxf(tmp_path):
    buildings = [{"footprint_2d": [(0, 0), (4, 0), (4, 4), (0, 4)], "holes_2d": [],
                  "assumed": False, "mesh": _bld()["mesh"]}]
    parcels = [{"boundary_2d": [(0, 0), (10, 0), (10, 10), (0, 10)],
                "jibun": "31-8대", "drape_3d": []}]
    contours = [{"level": 50.0, "is_major": True,
                 "points": [(0, 0), (10, 5), (20, 0)]}]
    path = export_siteplan_dxf(buildings, parcels, contours, str(tmp_path))
    doc = ezdxf.readfile(path)
    assert doc.header["$INSUNITS"] == 6
    layers = {ly.dxf.name for ly in doc.layers}
    assert {"BUILDING", "CADASTRE", "CADASTRE_LABEL"} <= layers
    ms = doc.modelspace()
    texts = [e for e in ms if e.dxftype() == "TEXT"]
    assert len(texts) == 1 and texts[0].dxf.text == "31-8대"   # 지번 라벨(한글)
    lw = [e for e in ms if e.dxftype() == "LWPOLYLINE"]
    assert len(lw) >= 3   # 건물 풋프린트 + 지적 경계 + 등고선


def test_siteplan_dxf_includes_pavement_layers(tmp_path):
    """siteplan에 도로·인도 2D 외곽선 레이어 추가 — 실무자 CAD 도면 스타일(도로·인도·지적·건물)."""
    road = trimesh.Trimesh(vertices=[[0, 0, 1], [10, 0, 1], [10, 2, 1], [0, 2, 1]],
                           faces=[[0, 1, 2], [0, 2, 3]])
    sw = trimesh.Trimesh(vertices=[[0, 3, 1], [10, 3, 1], [10, 4, 1], [0, 4, 1]],
                         faces=[[0, 1, 2], [0, 2, 3]])
    pavements = [{"class": "road", "mesh": road}, {"class": "sidewalk", "mesh": sw}]
    path = export_siteplan_dxf([], [], [], str(tmp_path), pavements=pavements)
    doc = ezdxf.readfile(path)
    layers = {ly.dxf.name for ly in doc.layers}
    assert {"ROAD", "SIDEWALK"} <= layers
    ms = doc.modelspace()
    road_pl = [e for e in ms if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "ROAD"]
    sw_pl = [e for e in ms if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "SIDEWALK"]
    assert len(road_pl) >= 1 and len(sw_pl) >= 1
    # 2D 외곽선(z 없이) — 도로 사각 외곽 꼭짓점 수 확인(폐합)
    pts = road_pl[0].get_points()
    assert len(pts) >= 4


def test_siteplan_dxf_includes_landcover_class_polygons(tmp_path):
    """siteplan에 녹지·하천 클린 벡터 폴리곤 레이어 — 삼각분류 지그재그 아닌 원본 경계.

    실무자: 삼각 메쉬 경계가 지그재그라 못 씀 → 클래스별 클린 폴리곤(라인)이 필요.
    """
    green = [(0, 0), (10, 0), (10, 10), (0, 10)]
    water = [(20, 0), (30, 0), (30, 5), (20, 5)]
    lc = {"green": [green], "water": [water]}
    path = export_siteplan_dxf([], [], [], str(tmp_path), landcover_polys=lc)
    doc = ezdxf.readfile(path)
    layers = {ly.dxf.name for ly in doc.layers}
    assert {"GREEN", "WATER"} <= layers
    ms = doc.modelspace()
    g = [e for e in ms if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "GREEN"]
    w = [e for e in ms if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "WATER"]
    assert len(g) >= 1 and len(w) >= 1
    assert g[0].closed                                    # 닫힌 폴리곤(면 경계)


def test_colorplan_dxf_hatch_fills(tmp_path):
    """2D 채색 평면 — 클래스별 SOLID HATCH(삼각형 없는 클린 색면). 실무자 '탑뷰 채색' 파일."""
    from terrain_engine.export import export_colorplan_dxf
    road = trimesh.Trimesh(vertices=[[0, 0, 1], [10, 0, 1], [10, 2, 1], [0, 2, 1]],
                           faces=[[0, 1, 2], [0, 2, 3]])
    pavements = [{"class": "road", "mesh": road}]
    lc = {"green": [[(0, 5), (10, 5), (10, 10), (0, 10)]]}
    bld = [{"footprint_2d": [(0, 20), (5, 20), (5, 25), (0, 25)], "holes_2d": []}]
    path = export_colorplan_dxf(bld, pavements, lc, str(tmp_path),
                                extent=(-1, -1, 30, 30))
    doc = ezdxf.readfile(path)
    layers = {ly.dxf.name for ly in doc.layers}
    assert {"ROAD", "GREEN", "BUILDING", "GROUND"} <= layers
    hatches = [e for e in doc.modelspace() if e.dxftype() == "HATCH"]
    hl = {h.dxf.layer for h in hatches}
    assert {"ROAD", "GREEN", "BUILDING"} <= hl              # 클래스별 색면
    road_h = [h for h in hatches if h.dxf.layer == "ROAD"][0]
    assert tuple(road_h.rgb) == (74, 74, 74)               # 도로 채움색


def test_siteplan_label_inside_concave_parcel(tmp_path):
    """오목(L자) 필지의 지번 라벨은 폴리곤 내부에 놓인다(정점 평균은 밖으로 샐 수 있음)."""
    from shapely.geometry import Point, Polygon
    L = [(0, 0), (10, 0), (10, 4), (4, 4), (4, 10), (0, 10)]   # L자 — 정점 평균≈(4.7,4.7)=노치(밖)
    parcels = [{"boundary_2d": L, "jibun": "9-9대", "drape_3d": []}]
    path = export_siteplan_dxf([], parcels, [], str(tmp_path))
    doc = ezdxf.readfile(path)
    texts = [e for e in doc.modelspace() if e.dxftype() == "TEXT"]
    assert len(texts) == 1
    x, y = texts[0].dxf.insert.x, texts[0].dxf.insert.y
    assert Polygon(L).contains(Point(x, y))            # 라벨 좌표가 필지 안


def _fc(m, cls="road", n=None):
    """앞 n개 face를 cls, 나머지 ground인 face_classes 배열."""
    n = len(m.faces) // 2 if n is None else n
    return np.array([cls] * n + ["ground"] * (len(m.faces) - n), dtype=object)


def test_obj_colored_scene_with_materials(tmp_path):
    """채색 모드: 클래스별 지오메트리+재질명, 지형 면 수 보존, MTL 생성."""
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",), buildings=[_bld()],
                 face_classes=_fc(m))
    sc = trimesh.load(files["obj"])
    assert isinstance(sc, trimesh.Scene)
    names = set(sc.geometry)
    assert any(n.startswith("TERRAIN_ROAD") for n in names)
    assert any(n.startswith("TERRAIN_GROUND") for n in names)
    assert any(n.startswith("BUILDING") for n in names)
    # n-gon 병합(선 정리) 후 면 개수는 줄어드는 게 의도된 설계라 1:1 보존 대신
    # bbox로 지형 전체가 손실 없이 커버되는지 확인(테스트 2 참고: 리더 삼각분할 한계).
    terrain_geoms = [g for n, g in sc.geometry.items() if n.startswith("TERRAIN")]
    tmin = np.min([g.bounds[0] for g in terrain_geoms], axis=0)
    tmax = np.max([g.bounds[1] for g in terrain_geoms], axis=0)
    assert np.allclose(tmin, m.bounds[0]) and np.allclose(tmax, m.bounds[1])
    # MTL 재질명 계약 (스펙 §1)
    mtls = [f for f in os.listdir(tmp_path) if f.endswith(".mtl")]
    assert mtls
    mtl_txt = "".join(open(os.path.join(tmp_path, f)).read() for f in mtls)
    assert "TERRAIN_ROAD" in mtl_txt and "BUILDING" in mtl_txt


def test_obj_colored_scene_without_buildings(tmp_path):
    """채색 모드는 건물이 없어도 Scene+MTL (스펙 §1 하위호환 경계).

    n-gon 병합 후 면 개수는 줄어드는 게 의도된 설계 → bbox 보존으로 검증
    (test_obj_plain_when_no_buildings과 동일 사유: 리더 팬 삼각분할 한계).
    """
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",), face_classes=_fc(m))
    sc = trimesh.load(files["obj"])
    assert isinstance(sc, trimesh.Scene)
    tmin = np.min([g.bounds[0] for g in sc.geometry.values()], axis=0)
    tmax = np.max([g.bounds[1] for g in sc.geometry.values()], axis=0)
    assert np.allclose(tmin, m.bounds[0]) and np.allclose(tmax, m.bounds[1])


def test_obj_plain_still_plain_without_face_classes(tmp_path):
    """face_classes 없으면 클래스별로 쪼개지지 않고 TERRAIN 단일 그룹(여전히 "plain").

    ★선 정리 이후 texture=False는 전부 n-gon 라이터(_objwriter) 공용 경로라
    (스펙: "solid-color path"는 색 유무와 무관하게 통일) mtllib 자체는 이제 항상 생긴다 —
    예전처럼 "MTL 자체가 없다"는 불변식은 설계상 더 이상 유효하지 않다. 대신 진짜
    확인해야 할 하위호환 불변식(클래스 분리가 안 일어난다/bbox 보존)을 검증한다.
    """
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",))
    txt = open(files["obj"]).read()
    assert "TERRAIN_" not in txt                        # 클래스별 분리 없음(여전히 plain)
    obj = trimesh.load(files["obj"])
    assert np.allclose(obj.bounds, m.bounds)


def test_mesh_dxf_class_layers_true_color(tmp_path):
    """채색 모드: TERRAIN_* 레이어(true color RGB=팔레트), 면 수 보존, TERRAIN 없음."""
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("mesh_dxf",), face_classes=_fc(m, "green"))
    doc = ezdxf.readfile(files["mesh_dxf"])
    layers = {ly.dxf.name: ly for ly in doc.layers}
    assert "TERRAIN_GREEN" in layers and "TERRAIN_GROUND" in layers
    assert "TERRAIN" not in layers                       # 단일 레이어 대체됨
    assert layers["TERRAIN_GREEN"].rgb == (0x66, 0xbb, 0x6a)   # 스펙 §1 팔레트
    f3d = [e for e in doc.modelspace() if e.dxftype() == "3DFACE"]
    assert len(f3d) == len(m.faces)
    assert {e.dxf.layer for e in f3d} == {"TERRAIN_GREEN", "TERRAIN_GROUND"}


def _blender():
    from terrain_engine.export import _find_blender
    return _find_blender()


@pytest.mark.skipif(_blender() is None,
                    reason="Blender 미설치 — fbx 왕복 검증 스킵")
def test_fbx_roundtrip_names_scale_cleanup(tmp_path):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    files = export_mesh_files(mesh, str(tmp_path), ("fbx",),
                              face_classes=["road", "ground"])
    assert os.path.basename(files["fbx"]) == "terrain.fbx"
    assert os.path.getsize(files["fbx"]) > 0
    # 임시 obj/mtl 정리 (스펙 §5) — fbx만 요청했으므로 남으면 안 됨
    assert not os.path.exists(os.path.join(str(tmp_path), "terrain.obj"))
    assert not os.path.exists(os.path.join(str(tmp_path), "material.mtl"))
    # Blender 재임포트 왕복 — 오브젝트명·치수(미터 보존)
    probe = os.path.join(os.path.dirname(__file__), "blender_probe_fbx.py")
    r = subprocess.run(
        [_blender(), "-b", "--factory-startup", "--python-exit-code", "1",
         "-P", probe, "--", files["fbx"]],
        capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    data = json.loads(r.stdout.split("PROBE:", 1)[1].splitlines()[0])
    objs = data["objects"]
    road = [n for n in objs if n.startswith("TERRAIN_ROAD")]
    ground = [n for n in objs if n.startswith("TERRAIN_GROUND")]
    assert road and ground
    assert abs(max(objs[road[0]]) - 10.0) < 0.1   # 10m 보존(스케일 회귀 차단)
    assert data["n_materials"] >= 2               # road·ground 재질(스펙 §5)


def test_fbx_not_requested_no_file(tmp_path):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    files = export_mesh_files(mesh, str(tmp_path), ("obj",))
    assert "fbx" not in files
    assert not os.path.exists(os.path.join(str(tmp_path), "terrain.fbx"))


def test_fbx_missing_blender_clear_error(tmp_path, monkeypatch):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    monkeypatch.setattr("terrain_engine.export._find_blender", lambda: None)
    with pytest.raises(RuntimeError, match="Blender 필요"):
        export_mesh_files(mesh, str(tmp_path), ("fbx",))


def test_fbx_timeout_converted_to_runtime_error(tmp_path, monkeypatch):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    monkeypatch.setattr("terrain_engine.export._find_blender",
                        lambda: "/fake/blender")

    def fake_run(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd=cmd, timeout=600)

    monkeypatch.setattr("terrain_engine.export.subprocess.run", fake_run)
    with pytest.raises(RuntimeError, match="타임아웃"):
        export_mesh_files(mesh, str(tmp_path), ("fbx",))


def test_fbx_nonzero_returncode_converted_to_runtime_error(tmp_path, monkeypatch):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    monkeypatch.setattr("terrain_engine.export._find_blender",
                        lambda: "/fake/blender")

    def fake_run(cmd, **kw):
        # Blender는 파이썬 트레이스백을 stdout으로도 흘림 → 진단에 둘 다 필요
        return subprocess.CompletedProcess(
            cmd, 1, stdout="Traceback: 스크립트 폭발", stderr="bpy 오류")

    monkeypatch.setattr("terrain_engine.export.subprocess.run", fake_run)
    with pytest.raises(RuntimeError, match="변환 실패") as ei:
        export_mesh_files(mesh, str(tmp_path), ("fbx",))
    msg = str(ei.value)
    assert "스크립트 폭발" in msg and "bpy 오류" in msg   # stdout·stderr 둘 다 포함


@pytest.mark.skipif(_blender() is None,
                    reason="Blender 미설치 — fbx 왕복 검증 스킵")
def test_fbx_with_obj_keeps_obj(tmp_path):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    files = export_mesh_files(mesh, str(tmp_path), ("obj", "fbx"),
                              face_classes=["road", "ground"])
    assert os.path.exists(files["obj"])           # 실물 obj 유지
    assert os.path.exists(os.path.join(str(tmp_path), "material.mtl"))
    assert os.path.getsize(files["fbx"]) > 0


def test_obj_texture_mode(tmp_path):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [12, 0, 0], [12, 12, 0], [0, 12, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    files = export_mesh_files(mesh, str(tmp_path), ("obj",),
                              face_classes=["road", "ground"], texture=True)
    sc = trimesh.load(files["obj"])
    # 각 지형 지오메트리에 텍스처 이미지·UV 존재
    tv = [g for n, g in sc.geometry.items() if n.startswith("TERRAIN_")]
    assert tv and all(getattr(g.visual, "uv", None) is not None for g in tv)
    assert all(getattr(g.visual, "material", None) is not None
               and g.visual.material.image is not None for g in tv)


def test_obj_texture_false_unchanged(tmp_path):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [12, 0, 0], [12, 12, 0], [0, 12, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    files = export_mesh_files(mesh, str(tmp_path), ("obj",),
                              face_classes=["road", "ground"])   # texture 기본 False
    sc = trimesh.load(files["obj"])
    tv = [g for n, g in sc.geometry.items() if n.startswith("TERRAIN_")]
    # 단색 모드: SimpleMaterial(색)만, UV 텍스처 이미지 없음
    assert tv and all(getattr(g.visual, "uv", None) is None for g in tv)


@pytest.mark.skipif(_blender() is None,
                    reason="Blender 미설치 — fbx 텍스처 검증 스킵")
def test_fbx_texture_cleanup(tmp_path):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [12, 0, 0], [12, 12, 0], [0, 12, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    files = export_mesh_files(mesh, str(tmp_path), ("fbx",),
                              face_classes=["road", "ground"], texture=True)
    assert os.path.getsize(files["fbx"]) > 0
    # fbx만 요청 → obj·mtl·png 잔존 없음(fbx 하나만)
    leftover = [f for f in os.listdir(str(tmp_path)) if f != "terrain.fbx"]
    assert leftover == [], leftover


def _pav(cls="road", z=0.1):
    m = trimesh.Trimesh(vertices=[[0, 0, z], [10, 0, z], [10, 10, z], [0, 10, z]],
                        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    return {"class": cls, "mesh": m}


def test_obj_includes_pavement_geometry(tmp_path):
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",),
                 face_classes=_fc(m, "green"), pavements=[_pav("road")])
    sc = trimesh.load(files["obj"])
    assert "ROAD" in sc.geometry                       # 드레이프 지오메트리
    assert any(n.startswith("TERRAIN_GREEN") for n in sc.geometry)


def test_mesh_dxf_includes_pavement_layer(tmp_path):
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("mesh_dxf",),
                 face_classes=_fc(m, "green"), pavements=[_pav("road")])
    doc = ezdxf.readfile(files["mesh_dxf"])
    layers = {ly.dxf.name: ly for ly in doc.layers}
    assert "ROAD" in layers
    assert layers["ROAD"].rgb == (0x4a, 0x4a, 0x4a)   # 스펙 §1 도로색
    f3d = [e for e in doc.modelspace()
           if e.dxftype() == "3DFACE" and e.dxf.layer == "ROAD"]
    assert len(f3d) == 2


def test_stl_merges_pavement(tmp_path):
    m = _small_mesh(); p = _pav("road")
    files = _emf(m, str(tmp_path), ("stl",), pavements=[p])
    stl = trimesh.load(files["stl"])
    assert len(stl.faces) == len(m.faces) + len(p["mesh"].faces)


def test_obj_pavement_texture_uv(tmp_path):
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",), face_classes=_fc(m, "green"),
                 pavements=[_pav("road")], texture=True)
    road = trimesh.load(files["obj"]).geometry["ROAD"]
    assert getattr(road.visual, "uv", None) is not None
    assert road.visual.material.image is not None


def test_obj_includes_pavement_without_face_classes(tmp_path):
    """face_classes 없이도 obj에 포장면 포함(stl·mesh_dxf와 대칭) — 리뷰 #1.

    plain 분기는 재질이 없어 재로드 이름이 안 남으므로(sibling 관례) obj 원문의
    오브젝트 마커로 지오메트리 손실 부재를 확인.
    """
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",), pavements=[_pav("road")])
    txt = open(files["obj"]).read()
    assert "o TERRAIN" in txt and "o ROAD" in txt      # 포장면 지오메트리 유지(누락 없음)


def test_skp_colored_groups(tmp_path):
    openskp = pytest.importorskip("openskp")
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    files = export_mesh_files(mesh, str(tmp_path), ("skp",),
                              face_classes=["road", "ground"])
    p = files["skp"]
    assert os.path.basename(p) == "terrain.skp" and os.path.getsize(p) > 0
    model = openskp.SkpFile.open(p).parse()          # 읽기전용 SkpModel(Task1 실증)
    names = {d.name for d in model.definitions.values()}
    assert names >= {"TERRAIN_ROAD", "TERRAIN_GROUND"}
    # 축척 보존 — SCALE=39.3701(인치) 적용 후 bbox 폭 ≈ 10m 상당
    xs = [v.x for d in model.definitions.values() for v in d.vertices.values()]
    assert max(xs) - min(xs) == pytest.approx(10 * 39.3701, rel=0.01)


def test_skp_includes_pavement(tmp_path):
    """드레이프 포장면도 skp에 별도 컴포넌트로 — obj/mesh_dxf/stl과 대칭."""
    openskp = pytest.importorskip("openskp")
    m = _small_mesh()
    files = export_mesh_files(m, str(tmp_path), ("skp",),
                              face_classes=_fc(m, "green"), pavements=[_pav("road")])
    model = openskp.SkpFile.open(files["skp"]).parse()
    names = {d.name for d in model.definitions.values()}
    assert "ROAD" in names and any(n.startswith("TERRAIN_GREEN") for n in names)


def test_skp_plain_and_buildings(tmp_path):
    openskp = pytest.importorskip("openskp")
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    box = trimesh.creation.box(extents=(2, 2, 6))
    files = export_mesh_files(mesh, str(tmp_path), ("skp",),
                              buildings=[{"mesh": box}])
    assert os.path.getsize(files["skp"]) > 0
    model = openskp.SkpFile.open(files["skp"]).parse()   # plain: TERRAIN + BUILDING
    names = {d.name for d in model.definitions.values()}
    assert names >= {"TERRAIN", "BUILDING"}


def test_skp_not_requested_no_file(tmp_path):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    files = export_mesh_files(mesh, str(tmp_path), ("obj",))
    assert "skp" not in files
    assert not os.path.exists(os.path.join(str(tmp_path), "terrain.skp"))


def test_skp_missing_openskp_clear_error(tmp_path, monkeypatch):
    mesh = trimesh.Trimesh(
        vertices=[[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    monkeypatch.setitem(sys.modules, "openskp", None)   # 임포트 실패 유도
    with pytest.raises(ImportError, match="pip install openskp"):
        export_mesh_files(mesh, str(tmp_path), ("skp",))


from terrain_engine.export import _export_mesh_dxf, _export_obj


def _flat_ribbon(z=50.17):
    m = trimesh.creation.box(extents=(4.0, 0.15, 0.001))
    m.apply_translation((2.0, 0.0, z))
    return m


def test_export_obj_marking_geometry_named(tmp_path):
    """마킹 pavement(class=marking_white)가 obj에 MARKING_WHITE 지오메트리로.

    plain 분기(face_classes=None)는 TERRAIN에 재질이 없어 trimesh 재로드가
    지오메트리 이름을 뭉갠다(sibling test_obj_includes_pavement_without_face_classes와
    동일 관례) → 원문 오브젝트 마커 + MTL 재질명으로 마킹 지오메트리 존재를 확인.
    """
    mesh = trimesh.creation.box(extents=(20, 20, 1))
    pavements = [{"class": "marking_white", "mesh": _flat_ribbon()}]
    p = str(tmp_path / "t.obj")
    _export_obj(mesh, [], p, face_classes=None, texture=False, pavements=pavements)
    txt = open(p).read()
    assert "o MARKING_WHITE" in txt                # 마킹 지오메트리 유지(KeyError 없이)
    mtl = "".join(open(os.path.join(str(tmp_path), f)).read()
                  for f in os.listdir(str(tmp_path)) if f.endswith(".mtl"))
    assert "MARKING_WHITE" in mtl                  # 단색 폴백 재질 생성


def test_export_obj_marking_solid_in_texture_mode(tmp_path):
    """텍스처 모드에서도 마킹은 단색(_texture_material=make_texture KeyError 회피)."""
    mesh = trimesh.creation.box(extents=(20, 20, 1))
    fc = np.array(["ground"] * len(mesh.faces))
    pavements = [{"class": "marking_yellow", "mesh": _flat_ribbon()}]
    p = str(tmp_path / "t.obj")
    _export_obj(mesh, [], p, face_classes=fc, texture=True, pavements=pavements)  # 예외 없이
    sc = trimesh.load(p)
    assert "MARKING_YELLOW" in set(sc.geometry)


def test_export_mesh_dxf_marking_layer(tmp_path):
    """mesh_dxf에 MARKING_WHITE 레이어."""
    import ezdxf
    mesh = trimesh.creation.box(extents=(20, 20, 1))
    pavements = [{"class": "marking_white", "mesh": _flat_ribbon()}]
    p = str(tmp_path / "t.dxf")
    _export_mesh_dxf(mesh, [], [], p, face_classes=None, pavements=pavements)
    doc = ezdxf.readfile(p)
    assert "MARKING_WHITE" in {ly.dxf.name for ly in doc.layers}


def test_pavement_color_centerline_is_cyan():
    from terrain_engine.export import _pavement_color
    assert _pavement_color("road_centerline") == "#00c8c8"


def _ribbon_pavement():
    """siteplan/colorplan 테스트용 road_centerline 리본 pavement(평평 쿼드)."""
    import trimesh
    m = trimesh.Trimesh(vertices=[[0, -0.1, 0], [10, -0.1, 0], [10, 0.1, 0], [0, 0.1, 0]],
                        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    return {"class": "road_centerline", "mesh": m}


def test_siteplan_road_centerline_single_line_not_ribbon(tmp_path):
    import ezdxf
    from terrain_engine.export import export_siteplan_dxf
    pav = [_ribbon_pavement()]                      # 리본 pavement(외곽 스킵돼야)
    lines = [[(0.0, 0.0), (10.0, 0.0)]]             # 단일 중심선
    p = export_siteplan_dxf([], [], [], str(tmp_path),
                            pavements=pav, road_centerlines=lines)
    doc = ezdxf.readfile(p)
    cl = [e for e in doc.modelspace()
          if e.dxf.layer == "ROAD_CENTERLINE" and e.dxftype() == "LWPOLYLINE"]
    assert len(cl) == 1                             # 단일선 1개(리본 외곽 2개 아님)
    assert len(cl[0]) == 2                          # 2점 폴리라인


def test_colorplan_skips_road_centerline(tmp_path):
    import ezdxf
    from terrain_engine.export import export_colorplan_dxf
    p = export_colorplan_dxf([], [_ribbon_pavement()], {}, str(tmp_path))
    doc = ezdxf.readfile(p)
    assert "ROAD_CENTERLINE" not in {e.dxf.layer for e in doc.modelspace()}
