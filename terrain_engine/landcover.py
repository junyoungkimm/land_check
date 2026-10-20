"""지형 삼각형의 피복(land cover) 분류. 스펙 §2 landcover 단위.

피복은 새 지오메트리를 만들지 않는다 — 기존 지형 면의 분류일 뿐이다.
클래스·색·우선순위는 v1 고정 상수(스펙 §1). 폴리곤 단위 격리(스킵+경고).
"""
import numpy as np
import shapely
from shapely.geometry import MultiPoint, Polygon
from shapely.strtree import STRtree

from .project import project_xy

# 분류 시 폴리곤 바깥 버퍼(m) — 공유 경계 삼각형 중심의 부동소수점 오차 흡수용.
_BOUNDARY_EPS_M = 0.1

# v1 고정 클래스 (스펙 §1) — priority 낮을수록 겹침에서 이김. ground는 미분류 기본값.
CLASSES = {
    "road":     {"color": "#4a4a4a", "priority": 0},
    "parking":  {"color": "#8a8a8a", "priority": 1},
    "water":    {"color": "#42a5f5", "priority": 2},
    "green":    {"color": "#66bb6a", "priority": 3},
    "forest":   {"color": "#2e7d32", "priority": 4},
    "sidewalk": {"color": "#b5b1a8", "priority": -1},  # 보도(밝은 회색) — NGII A0033320. 드레이프 전용.
    "ground":   {"color": "#bdbab2", "priority": 99},  # 밝은 콘크리트(도심 포장) — 흙색 #d7cbb5에서 조정(후보4종 계림동 비교)
}

# 드레이프 면(overlay)으로 표현하는 인공 포장면 — 삼각형 분류 아님.
# convert가 이 클래스를 classify_faces 입력에서 빼 pavement로 라우팅(스펙 §2·§4).
# road 실데이터는 sources/vworld_road_surface(수치지형도 실측 도로경계면 lt_c_n3a0010000),
# sidewalk는 sources/vworld_sidewalk(수치지형도 인도)로 유입. parking은 vworld_landcover(UPISUQ152).
DRAPED_CLASSES = ("road", "parking", "sidewalk")


def prepare_ring_polygon(ring, epsg, origin):
    """위경도 링 → 미터 좌표 shapely Polygon. -> (poly, None) 성공 / (None, 사유) 스킵.

    classify_faces·pavement.conform_ring_to_terrain 공유(리뷰 #5). <3점·비정상좌표·퇴화(면적0)·
    복구실패를 걸러 유효 Polygon(미터)을 반환. 자기교차 나비형은 buffer(0)로 복구하며
    이때 MultiPolygon일 수 있으니 파트 선택은 호출자 몫(용도별로 다름).
    """
    if len(ring) < 3:
        return None, "링 <3점"
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    if not np.all(np.isfinite(lons)) or not np.all(np.isfinite(lats)):
        return None, "좌표 비정상"
    # 투영 전 위경도 공간에서 convex hull 면적 체크 — 일직선 퇴화 링만 걸러낸다
    # (자기교차 나비형은 hull>0 → 투영 후 buffer(0) 복구 경로로).
    if MultiPoint(ring).convex_hull.area == 0:
        return None, "퇴화 링(면적 0)"
    xs, ys = project_xy(lons, lats, epsg, origin)
    poly = Polygon(zip(xs, ys))
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.is_empty:
        return None, "폴리곤 복구 실패"
    return poly, None


def classify_faces(landcover, mesh, epsg, origin):
    """표준 landcover 입력 → 삼각형별 클래스. -> (face_classes, n_polys, warnings)

    face_classes: len(mesh.faces) 길이 object 배열("road"/…/"ground").
    n_polys: 수용된(스킵되지 않은) 폴리곤 수.
    """
    warnings = []
    polys, prios, classes = [], [], []
    for item in landcover:
        cls = item.get("class")
        if cls == "ground":
            warnings.append("피복 클래스 'ground'는 기본값 — 입력 불가, 항목 무시")
            continue
        if cls not in CLASSES:
            warnings.append(f"미지 피복 클래스 '{cls}' — 항목 무시")
            continue
        for ring in item.get("rings") or []:
            try:
                poly, reason = prepare_ring_polygon(ring, epsg, origin)
                if poly is None:
                    warnings.append(f"피복({cls}) {reason} — 스킵")
                    continue
                polys.append(poly)
                prios.append(CLASSES[cls]["priority"])
                classes.append(cls)
            except Exception:
                warnings.append(f"피복({cls}) 폴리곤 처리 실패 — 스킵")
                continue
    face_classes = np.full(len(mesh.faces), "ground", dtype=object)
    if polys:
        # 경계 부동소수점 오차 흡수용 미세 버퍼 (스펙 §1 알려진 한계)
        buffered = [p.buffer(_BOUNDARY_EPS_M) for p in polys]
        tree = STRtree(buffered)
        cents = shapely.points(mesh.triangles_center[:, :2])
        f_idx, p_idx = tree.query(cents, predicate="within")  # 벌크 질의(스펙 §2)
        # 999 = 어떤 클래스 priority보다 큰 센티널 (CLASSES 확장 시 유지할 것)
        best = np.full(len(cents), 999, dtype=int)
        for fi, pj in zip(f_idx, p_idx):
            if prios[pj] < best[fi]:
                best[fi] = prios[pj]
                face_classes[fi] = classes[pj]
    return face_classes, len(polys), warnings


def split_by_class(mesh, face_classes):
    """클래스별 서브메쉬 분리(빈 클래스 생략). obj·mesh_dxf export 공유 헬퍼."""
    fc = np.asarray(face_classes, dtype=object)
    out = {}
    for cls in CLASSES:
        idx = np.where(fc == cls)[0]
        if len(idx):
            out[cls] = mesh.submesh([idx], append=True)
    return out
