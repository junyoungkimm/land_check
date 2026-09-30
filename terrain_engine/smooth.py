"""선형 스무딩 — 코너 보존 Chaikin(미터 좌표).

실무자 '수치지형도 선형이 arc를 딱딱 끊어서 투박, 대상지 근처는 부드럽게'.
완만한 꺾임(<threshold)만 라운딩하고 날카로운 코너(>=threshold, 교차로·건물 모서리)와
열린 선 양 끝점은 보존 → 곡선부만 부드러워지고 코너 오차 0. 각도·거리는 투영 미터에서 계산.
"""
import math


def _turn_deg(p0, p1, p2):
    """p1에서의 진행방향 꺾임각(0=직선, 90=직각). 퇴화 세그는 0."""
    ux, uy = p1[0] - p0[0], p1[1] - p0[1]
    vx, vy = p2[0] - p1[0], p2[1] - p1[1]
    nu = math.hypot(ux, uy)
    nv = math.hypot(vx, vy)
    if nu < 1e-12 or nv < 1e-12:
        return 0.0
    cos = max(-1.0, min(1.0, (ux * vx + uy * vy) / (nu * nv)))
    return math.degrees(math.acos(cos))


def _chamfer(prev, cur, nxt, t=0.25):
    """cur를 양 이웃 방향 t 지점 두 점으로 대체(코너 컷). t=0.25=Chaikin."""
    q = (cur[0] + t * (prev[0] - cur[0]), cur[1] + t * (prev[1] - cur[1]))
    r = (cur[0] + t * (nxt[0] - cur[0]), cur[1] + t * (nxt[1] - cur[1]))
    return q, r


def smooth_polyline(pts, angle_threshold_deg=35.0, iterations=2, closed=False):
    """미터 좌표 폴리라인/링 → 코너 보존 스무딩. -> 새 좌표 리스트[(x,y),...].

    꺾임각 >= angle_threshold_deg 정점(날카로운 코너)·열린선 양끝은 보존, 완만한 꺾임만 라운딩.
    closed=True면 링(첫=끝)으로 순환 처리. <3점은 그대로.
    """
    pts = [(float(p[0]), float(p[1])) for p in pts]
    if len(pts) < 3:
        return pts
    thr = angle_threshold_deg
    for _ in range(max(1, iterations)):
        if closed:
            verts = pts[:-1] if pts[0] == pts[-1] else pts[:]
            n = len(verts)
            if n < 3:
                break
            out = []
            for i in range(n):
                prev, cur, nxt = verts[i - 1], verts[i], verts[(i + 1) % n]
                if _turn_deg(prev, cur, nxt) >= thr:
                    out.append(cur)
                else:
                    q, r = _chamfer(prev, cur, nxt)
                    out.append(q)
                    out.append(r)
            out.append(out[0])                       # 재폐합
            pts = out
        else:
            out = [pts[0]]                           # 시작점 보존
            for i in range(1, len(pts) - 1):
                prev, cur, nxt = pts[i - 1], pts[i], pts[i + 1]
                if _turn_deg(prev, cur, nxt) >= thr:
                    out.append(cur)
                else:
                    q, r = _chamfer(prev, cur, nxt)
                    out.append(q)
                    out.append(r)
            out.append(pts[-1])                      # 끝점 보존
            pts = out
    return pts
