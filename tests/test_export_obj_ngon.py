import numpy as np
import trimesh
from terrain_engine import export


def _mesh_quad():
    return trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
                           faces=[[0, 1, 2], [0, 2, 3]], process=False)


def test_obj_writes_ngon_and_objects(tmp_path):
    mesh = _mesh_quad()
    bld = trimesh.creation.box(extents=[1, 1, 3]); bld.apply_translation([5, 5, 1.5])
    path = str(tmp_path / "t.obj")
    export._export_obj(mesh, [{"mesh": bld}], path, face_classes=None,
                       texture=False, pavements=[])
    text = open(path).read()
    assert "mtllib" in text
    assert "\no TERRAIN" in text or text.startswith("o TERRAIN")
    assert "\no BUILDING" in text
    flines = [ln for ln in text.splitlines() if ln.startswith("f ")]
    assert any(len(ln.split()) - 1 == 4 for ln in flines)      # n-gon 면(4정점) 존재
    sc = trimesh.load(path, process=False)                     # 재로드 OK(group_material)
    assert hasattr(sc, "geometry") and len(sc.geometry) >= 2


def test_obj_hole_preserved_via_triangulation(tmp_path):
    from shapely.geometry import Polygon
    ring = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)], [[(1, 1), (3, 1), (3, 3), (1, 3)]])
    v2, f = trimesh.creation.triangulate_polygon(ring, engine="earcut")
    v3 = np.column_stack([v2, np.zeros(len(v2))])
    m = trimesh.Trimesh(vertices=v3, faces=f, process=False)
    path = str(tmp_path / "hole.obj")
    export._export_obj(m, [], path, face_classes=None, texture=False, pavements=[])
    re = trimesh.load(path, process=False)
    geom = list(re.geometry.values())[0] if hasattr(re, "geometry") else re
    assert abs(geom.area - m.area) / m.area < 0.05             # 구멍 유지(면적 보존)
