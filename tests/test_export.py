import ezdxf
import numpy as np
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
    assert len(obj.faces) == len(m.faces)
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
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",), buildings=[_bld(), _bld()])
    txt = open(files["obj"]).read()
    assert "o TERRAIN" in txt and "o BUILDING_0" in txt   # 오브젝트 분리


def test_obj_plain_when_no_buildings(tmp_path):
    """건물 없으면 plain mesh — 재로드 face 수 = 지형 (하위호환)."""
    m = _small_mesh()
    files = _emf(m, str(tmp_path), ("obj",))
    obj = trimesh.load(files["obj"])
    assert len(obj.faces) == len(m.faces)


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
