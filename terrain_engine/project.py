"""위경도 → 한국 평면직각좌표계(미터) 변환. 스펙 §3 — 프로젝트 최대 리스크 지점.

한국 belt 4개: 서부 5185(CM 125°E) / 중부 5186(127°E) / 동부 5187(129°E) / 동해 5188(131°E).
BBox 중심 경도에서 가장 가까운 중앙자오선의 belt를 자동 선택해야 축척오차 < 0.1% 보장.
(틀린 belt 사용 시 0.147% = 1.4km당 2m 왜곡 — poc/verify_scale.py 실측)
"""
from functools import lru_cache

import numpy as np
from pyproj import Transformer

BELTS = [(5185, 125.0), (5186, 127.0), (5187, 129.0), (5188, 131.0)]
KOREA_LON_MIN, KOREA_LON_MAX = 124.0, 132.0


@lru_cache(maxsize=None)
def _transformer(from_crs, to_crs):
    """(from,to) crs별 Transformer 캐시 — 호출당 재생성 방지(드레이프 링·필지마다 반복
    호출됨). 단일스레드 파이프라인 전제. -> pyproj Transformer."""
    return Transformer.from_crs(from_crs, to_crs, always_xy=True)


def pick_belt(lon_center):
    """BBox 중심 경도로 belt 자동 선택. -> (epsg, 중앙자오선, warnings)"""
    warnings = []
    if not (KOREA_LON_MIN <= lon_center <= KOREA_LON_MAX):
        warnings.append(
            f"BBox 중심 경도 {lon_center:.3f}°E가 한국 범위(124~132°E) 밖 — "
            f"가장 가까운 belt로 진행 (축척 보장 없음)")
    epsg, cm = min(BELTS, key=lambda b: abs(b[1] - lon_center))
    return epsg, cm, warnings


def _to_belt(lons, lats, epsg):
    """위경도 배열 → belt 평면직각(m) 절대좌표. 지형·건물·지적 공통 투영."""
    tf = _transformer("EPSG:4326", f"EPSG:{epsg}")
    X, Y = tf.transform(np.asarray(lons, dtype=np.float64),
                        np.asarray(lats, dtype=np.float64))
    return np.asarray(X), np.asarray(Y)


def project_to_local(lons, lats, epsg):
    """위경도 배열 → belt 평면직각(m) → 로컬 원점 이동.

    로컬 원점 이동은 CAD에서 다루기 쉽게 하기 위함이며 축척에 영향 없음.
    -> (Xl, Yl, origin)  origin=(x0, y0) 절대 투영좌표(m)
    """
    X, Y = _to_belt(lons, lats, epsg)
    x0, y0 = float(X.min()), float(Y.min())
    return X - x0, Y - y0, (x0, y0)


def project_xy(lons, lats, epsg, origin):
    """위경도 배열 → belt 평면직각(m), 주어진 origin 차감.

    지형(project_to_local)과 동일 프레임에 건물·지적을 놓기 위함.
    -> (Xl, Yl)  각각 numpy 배열
    """
    X, Y = _to_belt(lons, lats, epsg)
    x0, y0 = origin
    return X - x0, Y - y0


def unproject_xy(xs, ys, epsg, origin):
    """belt 로컬 미터(origin 차감) → 위경도. project_xy의 역.

    드레이프 내부 그리드 정점의 고도 샘플용. -> (lons, lats) numpy 배열
    """
    x0, y0 = origin
    tf = _transformer(f"EPSG:{epsg}", "EPSG:4326")
    lons, lats = tf.transform(np.asarray(xs, dtype=np.float64) + x0,
                              np.asarray(ys, dtype=np.float64) + y0)
    return np.asarray(lons), np.asarray(lats)
