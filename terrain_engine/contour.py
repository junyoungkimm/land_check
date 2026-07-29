"""등고선 폴리라인 추출 (matplotlib marching squares). 스펙 §2 contour 단위.

평면 미터 좌표계에서 추출 — 위경도에서 뽑으면 축척이 깨진다.
"""
import math

import numpy as np
import matplotlib
# 헤드리스 기본값 — 호출자·환경(MPLBACKEND)이 백엔드를 이미 지정했으면 유지.
# (use("Agg", force=False)는 지정된 백엔드를 그대로 덮어써서 부적합 — force는 import 실패 처리용)
if matplotlib.rcParams._get_backend_or_none() is None:
    matplotlib.use("Agg")
import matplotlib.pyplot as plt


def extract_contours(Xg, Yg, Zg, interval=10.0, major_every=5):
    """등고선 추출. -> [{"level": float, "is_major": bool, "points": [(x, y), ...]}]

    level은 interval의 배수, is_major는 interval*major_every 배수(계곡선).
    DEM 고도 범위를 벗어나는 레벨은 만들지 않는다 (경계 퇴화 방지 위해 개구간).
    """
    zmin, zmax = float(np.min(Zg)), float(np.max(Zg))
    lo = math.floor(zmin / interval) * interval
    hi = math.ceil(zmax / interval) * interval
    levels = [float(l) for l in np.arange(lo, hi + interval, interval)
              if zmin < l < zmax]
    if not levels:
        return []
    out = []
    fig, ax = plt.subplots()
    try:
        cs = ax.contour(Xg, Yg, Zg, levels=levels)
        for level, segs in zip(cs.levels, cs.allsegs):
            is_major = round(level / interval) % major_every == 0
            for seg in segs:
                if len(seg) < 2:
                    continue
                out.append({"level": float(level), "is_major": is_major,
                            "points": [(float(px), float(py)) for px, py in seg]})
    finally:
        plt.close(fig)
    return out
