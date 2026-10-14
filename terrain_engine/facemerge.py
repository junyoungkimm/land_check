"""coplanar 삼각형 → n-gon 면 병합 (선 정리). export.py skp/obj가 소비.
알고리즘 검증: docs/superpowers/specs/2026-10-{07,14}-face-cleanup-*.md"""
import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

_EPS_AREA = 1e-6   # 제로면적만 스킵(마킹 점선 보존 — min_area 금지)


def _basis(normal):
    n = np.asarray(normal, float)
    nn = np.linalg.norm(n)
    n = n / nn if nn else np.array([0.0, 0.0, 1.0])
    ref = np.array([1.0, 0.0, 0.0]) if abs(n[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
    u = np.cross(n, ref); u /= (np.linalg.norm(u) or 1.0)
    v = np.cross(n, u)                      # u×v = n (오른손 기저)
    return u, v, n


def _signed_area(ring2d):
    a = 0.0
    for i in range(len(ring2d) - 1):
        x0, y0 = ring2d[i]; x1, y1 = ring2d[i + 1]
        a += x0 * y1 - x1 * y0
    return 0.5 * a


def _ring_to_3d(ring2d, origin, u, v, want_ccw):
    coords = list(ring2d)
    if (_signed_area(coords) < 0) == want_ccw:   # want_ccw면 area>0, hole이면 area<0
        coords = coords[::-1]
    return [tuple(origin + x * u + y * v) for x, y in coords[:-1]]  # 마지막 중복점 제거


def merge_submesh(mesh):
    """coplanar 인접 삼각형을 n-gon 면으로 병합(와인딩 교정). 비인접 단독삼각은 1면 유지.
    -> list[{"exterior":[(x,y,z)...], "holes":[[...]...], "normal":(nx,ny,nz)}]."""
    out = []
    if len(mesh.faces) == 0:
        return out
    fnormals = mesh.facets_normal
    covered = set()
    for gi, fidx in enumerate(mesh.facets):
        covered.update(int(i) for i in fidx)
        u, v, n = _basis(fnormals[gi])
        origin = np.asarray(mesh.vertices[mesh.faces[fidx[0]][0]], float)
        polys2d = []
        for fi in fidx:
            p3 = mesh.vertices[mesh.faces[fi]]
            p2 = [((p - origin) @ u, (p - origin) @ v) for p in p3]
            poly = Polygon(p2)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if not poly.is_empty:
                polys2d.append(poly)
        if not polys2d:
            continue
        merged = unary_union(polys2d).buffer(0)
        geoms = merged.geoms if merged.geom_type == "MultiPolygon" else [merged]
        for pg in geoms:
            if pg.is_empty or pg.area < _EPS_AREA:
                continue
            ext = _ring_to_3d(pg.exterior.coords, origin, u, v, want_ccw=True)
            holes = [_ring_to_3d(r.coords, origin, u, v, want_ccw=False)
                     for r in pg.interiors]
            out.append({"exterior": ext, "holes": holes, "normal": tuple(n)})
    for fi in range(len(mesh.faces)):          # facet 밖 단독 삼각형 유지
        if fi in covered:
            continue
        tri = [tuple(np.asarray(mesh.vertices[i], float)) for i in mesh.faces[fi]]
        out.append({"exterior": tri, "holes": [], "normal": tuple(mesh.face_normals[fi])})
    return out
