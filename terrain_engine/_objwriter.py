"""n-gon OBJ + MTL 직렬화 — trimesh는 n-gon을 못 써서 자체 구현.
그룹=(name, faces, rgb_or_None). faces=facemerge.Face 리스트. 구멍 면은 삼각형 폴백.
rgb는 _hex_rgb 관례(0-255 int 튜플) — MTL Kd는 0-1 float 요구라 여기서 정규화한다."""
import os

import numpy as np
import trimesh

from .facemerge import _basis


def _triangulate_face(face):
    """구멍 있는 면 → 평면 투영·삼각분할 → [(p0,p1,p2),...] (3D)."""
    from shapely.geometry import Polygon
    u, v, n = _basis(face["normal"])
    origin = np.asarray(face["exterior"][0], float)
    to2d = lambda p: ((np.asarray(p) - origin) @ u, (np.asarray(p) - origin) @ v)
    poly = Polygon([to2d(p) for p in face["exterior"]],
                   [[to2d(p) for p in h] for h in face["holes"]])
    v2, f = trimesh.creation.triangulate_polygon(poly, engine="earcut")
    back = [origin + x * u + y * v for x, y in v2]
    return [tuple(back[i] for i in tri) for tri in f]


def write_obj(groups, path, mtl_name="material.mtl"):
    vlines, flines = [], []
    vi = 1
    for name, faces, _rgb in groups:
        flines.append(f"o {name}")
        flines.append(f"usemtl {name}")
        for face in faces:
            if face["holes"]:
                for tri in _triangulate_face(face):
                    idx = []
                    for p in tri:
                        vlines.append("v %.6f %.6f %.6f" % tuple(p)); idx.append(vi); vi += 1
                    flines.append("f " + " ".join(str(i) for i in idx))
            else:
                idx = []
                for p in face["exterior"]:
                    vlines.append("v %.6f %.6f %.6f" % tuple(p)); idx.append(vi); vi += 1
                flines.append("f " + " ".join(str(i) for i in idx))
    with open(path, "w") as f:
        f.write(f"mtllib {mtl_name}\n")
        f.write("\n".join(vlines) + "\n")
        f.write("\n".join(flines) + "\n")
    with open(os.path.join(os.path.dirname(path) or ".", mtl_name), "w") as f:
        for name, _faces, rgb in groups:
            r, g, b = ((c / 255.0 for c in rgb) if rgb is not None else (0.8, 0.8, 0.8))
            f.write(f"newmtl {name}\nKd {r:.4f} {g:.4f} {b:.4f}\n\n")
