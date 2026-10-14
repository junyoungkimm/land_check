import numpy as np
import trimesh
import openskp
from shapely.geometry import Polygon
from terrain_engine import export


class _FakeComp:
    def __init__(self): self.faces = []; self.holes = []
    def add_face(self, pts, material=None, holes=()):
        self.faces.append(list(pts)); self.holes.append([list(h) for h in holes])
    def __enter__(self): return self
    def __exit__(self, *a): return False


class _FakeBuilder:
    def __init__(self): self.comps = []
    def add_material(self, name, rgb): return object()
    def add_component_definition(self, name):
        c = _FakeComp(); self.comps.append(c); return c
    def add_instance(self, comp, translation=None): pass
    def save(self, path): open(path, "wb").write(b"FAKE")


def test_skp_emits_ngon_faces(tmp_path, monkeypatch):
    builder = _FakeBuilder()
    monkeypatch.setattr(openskp, "create", lambda: builder)
    mesh = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
                           faces=[[0, 1, 2], [0, 2, 3]], process=False)
    export._export_skp(mesh, [], str(tmp_path / "t.skp"))
    added = [f for c in builder.comps for f in c.faces]
    assert added and any(len(f) == 4 for f in added)
    assert all(len(f) >= 3 for f in added)


def test_skp_forwards_holes(tmp_path, monkeypatch):
    builder = _FakeBuilder()
    monkeypatch.setattr(openskp, "create", lambda: builder)
    ring = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)],
                   [[(1, 1), (3, 1), (3, 3), (1, 3)]])
    v2, f = trimesh.creation.triangulate_polygon(ring, engine="earcut")
    v3 = np.column_stack([v2, np.zeros(len(v2))])
    mesh = trimesh.Trimesh(vertices=v3, faces=f, process=False)
    export._export_skp(mesh, [], str(tmp_path / "t.skp"))
    assert any(h for comp in builder.comps for h in comp.holes)
