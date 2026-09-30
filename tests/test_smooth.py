import math

import numpy as np
from terrain_engine.smooth import smooth_polyline


def _turn_angles(pts):
    a = []
    for i in range(1, len(pts) - 1):
        u = np.array(pts[i]) - np.array(pts[i - 1])
        v = np.array(pts[i + 1]) - np.array(pts[i])
        nu, nv = np.linalg.norm(u), np.linalg.norm(v)
        if nu > 1e-9 and nv > 1e-9:
            a.append(math.degrees(math.acos(np.clip(u.dot(v) / (nu * nv), -1, 1))))
    return a


def test_smooth_preserves_sharp_corner():
    """날카로운 코너(90°)는 그대로 보존 — 교차로·건물 모서리 안 뭉갬(오차 0)."""
    pts = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0)]     # (10,0)에서 90° 꺾임
    out = smooth_polyline(pts, angle_threshold_deg=35.0, iterations=2)
    coords = [(round(x, 6), round(y, 6)) for x, y in out]
    assert (10.0, 0.0) in coords                       # 코너 정점 보존


def test_smooth_rounds_gentle_bend():
    """완만한 꺾임(~5.7°)은 라운딩 — 원 정점 제거되고 점 추가."""
    pts = [(0.0, 0.0), (10.0, 0.0), (20.0, 1.0)]       # (10,0)에서 ~5.7° 완만
    out = smooth_polyline(pts, angle_threshold_deg=35.0, iterations=1)
    coords = [(round(x, 6), round(y, 6)) for x, y in out]
    assert (10.0, 0.0) not in coords                   # 완만 정점은 라운딩됨
    assert len(out) > len(pts)                         # 점 추가(부드럽게)


def test_smooth_keeps_endpoints_open():
    """열린 선의 양 끝점은 보존."""
    pts = [(0.0, 0.0), (10.0, 0.5), (20.0, 0.0), (30.0, 0.5)]
    out = smooth_polyline(pts, angle_threshold_deg=35.0, iterations=2)
    assert tuple(out[0]) == (0.0, 0.0)
    assert tuple(out[-1]) == (30.0, 0.5)


def test_smooth_bounded_deviation_on_gentle():
    """완만부 스무딩 오차는 작다 — 원 정점에서 라운딩 결과까지 거리 < 세그의 절반."""
    pts = [(0.0, 0.0), (10.0, 0.0), (20.0, 2.0)]       # 세그 10m, 완만
    out = np.array(smooth_polyline(pts, angle_threshold_deg=35.0, iterations=2))
    corner = np.array([10.0, 0.0])
    dmin = min(np.linalg.norm(out - corner, axis=1))   # 라운딩 곡선이 원 코너에 얼마나 붙나
    assert dmin < 5.0                                   # 코너 근처(세그 10m의 절반 이내)


def test_smooth_short_line_unchanged():
    """2점(직선)은 라운딩할 내부 정점 없음 — 그대로."""
    pts = [(0.0, 0.0), (10.0, 0.0)]
    assert smooth_polyline(pts, iterations=2) == pts


def test_smooth_closed_ring_preserves_sharp():
    """닫힌 링도 날카로운 코너 보존(사각형 90° 모서리)."""
    ring = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0)]
    out = smooth_polyline(ring, angle_threshold_deg=35.0, iterations=2, closed=True)
    coords = [(round(x, 6), round(y, 6)) for x, y in out]
    for c in [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]:
        assert c in coords                             # 네 모서리 전부 보존
