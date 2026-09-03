"""인공 포장면(도로·주차장) 폴리곤 → 지형 드레이프 순응 삼각 면. 스펙 §2.

삼각형 분류 대신 벡터 경계를 지형에 밀착시킨 별도 면(overlay, +offset). 경계 densify +
내부 그리드 + scipy Delaunay + 폴리곤 중심점 필터로 지형 순응(긴 스팬 배제 → 뜸/관통 없음).
링 단위 격리(스킵+경고). 순수 함수(네트워크 무관).
"""
import numpy as np
import shapely
import trimesh
from scipy.spatial import Delaunay
from shapely.geometry import MultiPoint, Polygon

from .drape import densify_ring_ll
from .landcover import DRAPED_CLASSES
from .project import project_xy, unproject_xy

DRAPE_OFFSET_M = 0.15   # 지형 위 미세 들어올림 — z-fighting 방지(스펙 §2)


def _conform_mesh(ring, epsg, origin, elev_fn, densify_m, offset):
    """단일 링 → 지형 순응 드레이프 Trimesh. -> (mesh, None) 또는 (None, 사유)."""
    lons = [p[0] for p in ring]; lats = [p[1] for p in ring]
    if len(ring) < 3:
        return None, "링 <3점"
    if not (np.all(np.isfinite(lons)) and np.all(np.isfinite(lats))):
        return None, "좌표 비정상"
    if MultiPoint(ring).convex_hull.area == 0:
        return None, "퇴화 링(면적 0)"
    xs, ys = project_xy(lons, lats, epsg, origin)
    poly = Polygon(zip(xs, ys))
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.is_empty or poly.area < 1.0:
        return None, "무효/면적<1㎡"
    if poly.geom_type != "Polygon":                        # buffer(0) → MultiPolygon: 최대 파트
        poly = max(poly.geoms, key=lambda g: g.area)
    # 경계 densify(위경도) → 미터 + 고도
    blon, blat = densify_ring_ll(ring, epsg, origin, densify_m)
    bx, by = project_xy(blon, blat, epsg, origin)
    bz = np.array([elev_fn(lo, la) + offset for lo, la in zip(blon, blat)])
    # 내부 그리드(미터) — 넓은 면 중앙 순응
    minx, miny, maxx, maxy = poly.bounds
    gx = np.arange(minx + densify_m / 2, maxx, densify_m)
    gy = np.arange(miny + densify_m / 2, maxy, densify_m)
    if len(gx) and len(gy):
        GX, GY = np.meshgrid(gx, gy)
        cand = np.column_stack([GX.ravel(), GY.ravel()])
        ipts = cand[shapely.contains(poly, shapely.points(cand))]
    else:
        ipts = np.empty((0, 2))
    if len(ipts):
        ilon, ilat = unproject_xy(ipts[:, 0], ipts[:, 1], epsg, origin)
        iz = np.array([elev_fn(lo, la) + offset
                       for lo, la in zip(np.atleast_1d(ilon), np.atleast_1d(ilat))])
        P2 = np.vstack([np.column_stack([bx, by]), ipts])
        Z = np.concatenate([bz, iz])
    else:
        P2 = np.column_stack([bx, by])
        Z = bz
    if len(P2) < 3:
        return None, "정점 <3"
    try:
        d = Delaunay(P2)
    except Exception:
        return None, "삼각분할 실패"
    cent = P2[d.simplices].mean(axis=1)
    faces = d.simplices[shapely.contains(poly, shapely.points(cent))]
    if len(faces) == 0:
        return None, "빈 면"
    # 근공선(near-collinear) 경계 슬리버 배제: 매우 길고 평평한 변에서 scipy Delaunay가
    # (수치적으로 co-circular) 경계점을 건너뛰어 잇는 얇은 삼각형(면적 거의 0)을 만들 수
    # 있음 — 최장변으로 걸러낸다(실면적 손실 무시 가능, 순응 지오메트리엔 무해).
    fv = P2[faces]
    long_edges = np.linalg.norm(fv[:, [0, 1, 2]] - fv[:, [1, 2, 0]], axis=2)
    faces = faces[long_edges.max(axis=1) <= 4 * densify_m]
    if len(faces) == 0:
        return None, "빈 면"
    verts = np.column_stack([P2[:, 0], P2[:, 1], Z])
    return trimesh.Trimesh(vertices=verts, faces=faces, process=False), None


def drape_pavement(landcover, epsg, origin, elev_fn, densify_m, offset=DRAPE_OFFSET_M):
    """표준 landcover → 드레이프 면 리스트. -> ([{"class","mesh"}], warnings).

    class ∈ DRAPED_CLASSES 항목만 처리(그 외 조용히 무시). 링 단위 격리(스킵+경고).
    """
    results, warnings = [], []
    for item in landcover:
        cls = item.get("class")
        if cls not in DRAPED_CLASSES:
            continue
        for ring in item.get("rings") or []:
            mesh, err = _conform_mesh(ring, epsg, origin, elev_fn, densify_m, offset)
            if mesh is None:
                warnings.append(f"포장면({cls}) {err} — 스킵")
                continue
            results.append({"class": cls, "mesh": mesh})
    return results, warnings
