"""지적 경계 → belt 미터 투영 + densify + 3D 드레이프 + 2D. 스펙 §2 cadastre 단위.

긴 세그먼트를 densify_m 간격으로 분할 후 고도 샘플(미분할 시 지형 관통/부유).
투영은 링당 배치로 처리(점마다 Transformer 재생성 회피).
"""
import math

import numpy as np

from .project import project_xy


def _densify_drape(ring, epsg, origin, elev_fn, densify_m):
    """경계 링 → densify 후 (x, y, z) 리스트 (z=지형고도+0.5m). 투영은 배치 2회."""
    rlons = [q[0] for q in ring]; rlats = [q[1] for q in ring]
    rx, ry = project_xy(rlons, rlats, epsg, origin)      # 원본 링 투영(세그먼트 길이용)
    dlons, dlats = [], []
    for i in range(len(ring) - 1):
        seglen = math.hypot(rx[i + 1] - rx[i], ry[i + 1] - ry[i])
        n = max(1, int(seglen // densify_m))
        for t in np.linspace(0.0, 1.0, n, endpoint=False):
            dlons.append(rlons[i] + (rlons[i + 1] - rlons[i]) * t)
            dlats.append(rlats[i] + (rlats[i + 1] - rlats[i]) * t)
    dlons.append(rlons[-1]); dlats.append(rlats[-1])
    dx, dy = project_xy(dlons, dlats, epsg, origin)      # densified 점 배치 투영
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
