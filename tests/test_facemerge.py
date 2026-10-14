import numpy as np
import trimesh
from shapely.geometry import Polygon
from terrain_engine.facemerge import merge_submesh


def _newell(pts):
    n = np.zeros(3); m = len(pts)
    for i in range(m):
        a, b = pts[i], pts[(i + 1) % m]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    nn = np.linalg.norm(n)
    return n / nn if nn else n


def test_flat_quad_two_tris_merge_to_one():
    m = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
                        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    faces = merge_submesh(m)
    assert len(faces) == 1
    assert len(faces[0]["exterior"]) == 4
    assert np.allclose(np.abs(faces[0]["normal"]), [0, 0, 1], atol=1e-6)


def test_box_merges_to_six_faces_outward():
    m = trimesh.creation.box(extents=[2, 2, 2])     # 12 삼각형, 6 면
    faces = merge_submesh(m)
    assert len(faces) == 6
    for f in faces:
        assert len(f["exterior"]) == 4
        assert np.dot(_newell(f["exterior"]), f["normal"]) > 0.99


def test_winding_corrected_road_like():
    m = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
                        faces=[[0, 2, 1], [0, 3, 2]], process=False)  # CW
    faces = merge_submesh(m)
    assert len(faces) == 1
    assert np.dot(_newell(faces[0]["exterior"]), faces[0]["normal"]) > 0.99


def test_hole_preserved():
    ring = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)],
                   [[(1, 1), (3, 1), (3, 3), (1, 3)]])
    v2, f = trimesh.creation.triangulate_polygon(ring, engine="earcut")
    v3 = np.column_stack([v2, np.zeros(len(v2))])
    m = trimesh.Trimesh(vertices=v3, faces=f, process=False)
    faces = merge_submesh(m)
    assert len(faces) == 1
    assert len(faces[0]["holes"]) == 1


def test_small_real_face_kept_not_min_area():
    s = 0.7
    m = trimesh.Trimesh(vertices=[[0, 0, 0], [s, 0, 0], [s, s, 0], [0, s, 0]],
                        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    faces = merge_submesh(m)
    assert len(faces) == 1


def test_singleton_triangle_kept():
    m = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
                        faces=[[0, 1, 2]], process=False)
    faces = merge_submesh(m)
    assert len(faces) == 1 and len(faces[0]["exterior"]) == 3


def test_empty_mesh_returns_empty():
    m = trimesh.Trimesh(vertices=np.zeros((0, 3)), faces=np.zeros((0, 3), int), process=False)
    assert merge_submesh(m) == []
