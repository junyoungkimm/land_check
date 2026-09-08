"""인공 포장면(도로·주차장) 폴리곤 → 지형 드레이프 순응 삼각 면. 스펙 §2.

삼각형 분류 대신 벡터 경계를 지형에 밀착시킨 별도 면(overlay, +offset). 경계 densify +
내부 그리드 + scipy Delaunay + 폴리곤 중심점 필터로 지형 순응(긴 스팬 배제 → 뜸/관통 없음).
링 단위 격리(스킵+경고). 순수 함수(네트워크 무관).
"""
import numpy as np
import shapely
import trimesh
from scipy.spatial import Delaunay
from shapely.geometry import box

from .drape import densify_ring_ll
from .landcover import DRAPED_CLASSES, prepare_ring_polygon
from .project import project_xy, unproject_xy

DRAPE_OFFSET_M = 0.15   # 지형 위 미세 들어올림 — z-fighting 방지(스펙 §2)


def _sample_z(lons, lats, elev_fn, offset):
    """(lons, lats) 위경도 → 지형고도+offset numpy 배열. 경계·내부 고도 샘플 공용."""
    return np.array([elev_fn(lo, la) + offset
                     for lo, la in zip(np.atleast_1d(lons), np.atleast_1d(lats))])


def _prune_slivers(P2, faces, densify_m):
    """근공선 퇴화 슬리버('길고 + 얇은' 삼각형)만 배제 — 정상적인 긴 삼각형은 보존.

    scipy Delaunay는 매우 길고 평평한 경계에서 (수치적으로 co-circular) 중간 경계점을
    건너뛰어 잇는, 면적이 거의 0인 얇은 삼각형을 만들어 뜸/관통을 낸다. 최장변만으로
    걸러내면 폴리곤을 정상적으로 가로지르는 긴(두꺼운) 삼각형까지 떨궈 국소 구멍/빈 면이
    날 수 있으므로(리뷰 #3), 최단 고도(=2·면적/최장변)까지 함께 봐 '길고 얇은' 것만 없앤다.
    """
    if len(faces) == 0:
        return faces
    fv = P2[faces]
    Lmax = np.linalg.norm(fv[:, [0, 1, 2]] - fv[:, [1, 2, 0]], axis=2).max(axis=1)
    e0, e1 = fv[:, 1] - fv[:, 0], fv[:, 2] - fv[:, 0]
    area2 = np.abs(e0[:, 0] * e1[:, 1] - e0[:, 1] * e1[:, 0])   # = 2·면적
    height = np.divide(area2, Lmax, out=np.full_like(area2, np.inf), where=Lmax > 0)
    sliver = (Lmax > 4 * densify_m) & (height < 0.5 * densify_m)  # 길고 얇음(면적≈0)
    return faces[~sliver]


def conform_ring_to_terrain(ring, epsg, origin, elev_fn, densify_m, offset,
                            clipbox=None, min_area=1.0):
    """단일 링 → 지형 순응 드레이프 Trimesh. -> (mesh, note).

    pavement·marking 공유 헬퍼: 도로/주차 포장면과 얇은 마킹 리본이 동일 로직으로
    지형에 순응한다. min_area(㎡): 이보다 작은 링은 스킵(기본 1.0). 마킹처럼 <1㎡
    얇은 리본을 통과시키려면 낮춘다(예: 0.02).
    성공: (mesh, None) 또는 (mesh, 비치명경고). 스킵: (None, 사유).
    clipbox=(minx,miny,maxx,maxy) 미터: 주면 폴리곤을 DEM(bbox) 범위로 클립(지형 밖 배제).
    """
    poly, reason = prepare_ring_polygon(ring, epsg, origin)   # 공유 헬퍼(리뷰 #5)
    if poly is None:
        return None, reason
    if poly.area < min_area:
        return None, "면적<min_area"
    note = None
    if poly.geom_type != "Polygon":            # buffer(0) → MultiPolygon: 최대 파트만 사용
        parts = sorted(poly.geoms, key=lambda g: g.area, reverse=True)
        poly = parts[0]
        dropped = sum(g.area for g in parts[1:])
        if dropped >= 1.0:                     # 무경고 폐기 금지(리뷰): 데이터 품질 신호
            note = f"buffer(0) 다중 파트 — 최대 파트만 사용(폐기 {dropped:.0f}㎡)"
    if clipbox is not None:                    # DEM(bbox) 범위로 클립 — 지형 없는 영역 배제(리뷰 #8)
        poly = poly.intersection(box(*clipbox))
        if poly.is_empty or poly.area < min_area:   # min_area 일관 — 마킹 점선(0.45㎡) 클립 후 생존
            return None, "bbox 밖(클립 후 면적<min_area)"
        if poly.geom_type != "Polygon":        # 클립이 분할 → 최대 파트
            poly = max(poly.geoms, key=lambda g: g.area)
    # 공간 인덱스 준비 — 아래 대량 point-in-polygon(내부그리드·중심점 필터)을
    # O(후보점×경계정점)에서 인덱스 질의로. 정점 수천짜리 실데이터 폴리곤 필수(리뷰 #4).
    shapely.prepare(poly)
    # 경계 densify: 최종 poly.exterior 기준(클립·buffer(0)·자기교차 모두 반영 — 리뷰 #2·#8).
    # 미터 정점 → 위경도 역투영 후 공유 헬퍼로 densify(고도 샘플은 위경도).
    ex_x, ex_y = poly.exterior.coords.xy
    ex_lon, ex_lat = unproject_xy(np.asarray(ex_x), np.asarray(ex_y), epsg, origin)
    blon, blat = densify_ring_ll(list(zip(ex_lon, ex_lat)), epsg, origin, densify_m)
    bx, by = project_xy(blon, blat, epsg, origin)
    bz = _sample_z(blon, blat, elev_fn, offset)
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
        iz = _sample_z(ilon, ilat, elev_fn, offset)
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
    # 근공선(near-collinear) 경계 슬리버 배제(면적≈0 얇은 삼각형) — 길고 얇은 것만.
    faces = _prune_slivers(P2, faces, densify_m)
    if len(faces) == 0:
        return None, "빈 면"
    verts = np.column_stack([P2[:, 0], P2[:, 1], Z])
    mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    mesh.remove_unreferenced_vertices()        # 필터로 떨군 면의 고아 정점 정리(export 부풀림 방지)
    return mesh, note


def drape_pavement(landcover, epsg, origin, elev_fn, densify_m,
                   offset=DRAPE_OFFSET_M, clipbox=None):
    """표준 landcover → 드레이프 면 리스트. -> ([{"class","mesh"}], warnings).

    class ∈ DRAPED_CLASSES 항목만 처리(그 외 조용히 무시). 링 단위 격리(스킵+경고).
    clipbox=(minx,miny,maxx,maxy) 미터: 주면 폴리곤을 DEM(bbox) 범위로 클립(리뷰 #8).
    """
    results, warnings = [], []
    for item in landcover:
        cls = item.get("class")
        if cls not in DRAPED_CLASSES:
            continue
        for ring in item.get("rings") or []:
            try:                               # 링 단위 격리: 나쁜 좌표 1개가 convert 중단 못 함
                mesh, note = conform_ring_to_terrain(ring, epsg, origin, elev_fn,
                                                     densify_m, offset, clipbox)
            except Exception:
                warnings.append(f"포장면({cls}) 처리 실패 — 스킵")
                continue
            if mesh is None:
                warnings.append(f"포장면({cls}) {note} — 스킵")
                continue
            if note:                           # 성공했지만 비치명 경고(예: 파트 폐기)
                warnings.append(f"포장면({cls}) {note}")
            results.append({"class": cls, "mesh": mesh})
    return results, warnings
