"""지형 격자에서 임의 위경도 지점의 고도를 샘플. 스펙 §2 drape 단위.

건물 기저·지적 드레이프에 사용. grid는 Z.shape에서 유도(MAX_GRID 클램프 안전),
bbox 밖은 경계값으로 clip(선형 외삽 위험 방지).
"""
import math
import numpy as np
from scipy.interpolate import RegularGridInterpolator

from .project import project_xy


def make_elevation_fn(bbox, Z):
    """-> fn(lon, lat) -> elev(float). Z는 (g,g), row 0 = lat_min 규약."""
    lon_min, lat_min, lon_max, lat_max = bbox
    g = Z.shape[0]
    lons = np.linspace(lon_min, lon_max, g)
    lats = np.linspace(lat_min, lat_max, g)
    interp = RegularGridInterpolator((lats, lons), Z)

    def elev(lon, lat):
        la = min(max(lat, lat_min), lat_max)   # bbox clip
        lo = min(max(lon, lon_min), lon_max)
        return float(interp([[la, lo]])[0])

    return elev


def densify_ring_ll(ring, epsg, origin, densify_m):
    """경계 링을 닫아 각 변을 미터 길이 기준 ≤densify_m로 분할. -> (dlons, dlats).

    반환은 열린 loop(첫 점 반복 안 함) — earcut/Delaunay 경계·닫힌 폴리라인 공용.
    세그먼트 길이는 belt 투영 미터로 측정, 점 보간은 위경도 선형(고도 샘플 위해 lon/lat 유지).
    """
    r = list(ring)
    if r[0] != r[-1]:
        r = r + [r[0]]                                # 닫는 변 포함
    rlons = [q[0] for q in r]; rlats = [q[1] for q in r]
    rx, ry = project_xy(rlons, rlats, epsg, origin)
    dlons, dlats = [], []
    for i in range(len(r) - 1):
        seglen = math.hypot(rx[i + 1] - rx[i], ry[i + 1] - ry[i])
        n = max(1, math.ceil(seglen / densify_m))     # ceil: 간격 ≤ densify_m
        for t in np.linspace(0.0, 1.0, n, endpoint=False):
            dlons.append(rlons[i] + (rlons[i + 1] - rlons[i]) * t)
            dlats.append(rlats[i] + (rlats[i + 1] - rlats[i]) * t)
    return dlons, dlats
