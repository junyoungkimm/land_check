"""점군 → 딜로니 삼각분할 → 3D 메쉬. 스펙 §2 mesh 단위."""
import numpy as np
from scipy.spatial import Delaunay
import trimesh


def build_mesh(x, y, z):
    """로컬 미터 좌표 점군 → trimesh.Trimesh.

    process=False: trimesh의 정점 병합/재정렬을 막아 입력 순서를 보존한다.
    """
    xy = np.column_stack([np.ravel(x), np.ravel(y)])
    tri = Delaunay(xy)
    verts = np.column_stack([xy, np.ravel(z)])
    return trimesh.Trimesh(vertices=verts, faces=tri.simplices, process=False)
