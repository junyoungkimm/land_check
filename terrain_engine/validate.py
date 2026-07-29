"""축척·단위 검증 → Report 수치 생성. 스펙 §2 validate 단위.

투영 좌표계상 거리 vs 지구 타원체상 실제 측지 거리(pyproj.Geod)를 비교한다.
격자 규약(row 0 = lat_min)에 의존 — source.load_dem 반환 순서와 일치해야 한다.
"""
import math

import numpy as np
from pyproj import Geod

_GEOD = Geod(ellps="WGS84")


def scale_error_pct(bbox, Xl, Yl, grid):
    """BBox 동서/남북 변의 (투영거리 vs 측지거리) 최대 오차(%).

    Xl, Yl은 raveled (grid*grid,) 로컬 미터 좌표, row 0 = lat_min 규약.
    로컬 원점 이동은 평행이동이라 거리에 영향 없음.
    """
    lon_min, lat_min, lon_max, lat_max = bbox
    _, _, g_ew = _GEOD.inv(lon_min, lat_min, lon_max, lat_min)
    _, _, g_ns = _GEOD.inv(lon_min, lat_min, lon_min, lat_max)
    X, Y = np.ravel(Xl), np.ravel(Yl)
    p_ew = math.hypot(X[grid - 1] - X[0], Y[grid - 1] - Y[0])      # 첫 행 = 남쪽 변
    p_ns = math.hypot(X[(grid - 1) * grid] - X[0], Y[(grid - 1) * grid] - Y[0])  # 첫 열 = 서쪽 변
    return max(abs((p_ew - g_ew) / g_ew), abs((p_ns - g_ns) / g_ns)) * 100.0


def unit_check(Xl):
    """로컬 좌표가 '도'가 아닌 '미터'인지 sanity 검사 (수십km 날아감 버그 탐지)."""
    span = float(np.max(Xl))
    return bool(50.0 < span < 100000.0)
