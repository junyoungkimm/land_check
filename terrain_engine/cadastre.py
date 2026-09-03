"""지적 경계 → belt 미터 투영 + densify + 3D 드레이프 + 2D. 스펙 §2 cadastre 단위.

긴 세그먼트를 densify_m 간격으로 분할 후 고도 샘플(미분할 시 지형 관통/부유).
투영은 링당 배치로 처리(점마다 Transformer 재생성 회피).
"""
from .drape import densify_ring_ll
from .project import project_xy


def _densify_drape(ring, epsg, origin, elev_fn, densify_m):
    """경계 링 → densify 후 (x, y, z) 리스트 (z=지형고도+0.5m). 닫힌 loop.

    densify는 공유 헬퍼(drape.densify_ring_ll) 사용. 여기선 닫기·투영·고도만 담당.
    """
    dlons, dlats = densify_ring_ll(ring, epsg, origin, densify_m)
    dlons = dlons + [dlons[0]]; dlats = dlats + [dlats[0]]     # 닫힌 루프
    dx, dy = project_xy(dlons, dlats, epsg, origin)
    return [(float(dx[k]), float(dy[k]), elev_fn(dlons[k], dlats[k]) + 0.5)
            for k in range(len(dlons))]


def project_parcels(cadastre, epsg, origin, elev_fn, densify_m):
    """-> ([{"drape_3d","boundary_2d","jibun"}], warnings)."""
    results, warnings = [], []
    for p in cadastre:
        ring = p.get("boundary") or []
        if len(ring) < 3:
            warnings.append("지적 경계 <3점 — 스킵"); continue
        drape = _densify_drape(ring, epsg, origin, elev_fn, densify_m)
        xs, ys = project_xy([q[0] for q in ring], [q[1] for q in ring], epsg, origin)
        results.append({
            "drape_3d": drape,
            "boundary_2d": [(float(x), float(y)) for x, y in zip(xs, ys)],
            "jibun": p.get("jibun"),
        })
    return results, warnings
