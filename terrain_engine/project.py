"""위경도 → 한국 평면직각좌표계(미터) 변환. 스펙 §3 — 프로젝트 최대 리스크 지점.

한국 belt 4개: 서부 5185(CM 125°E) / 중부 5186(127°E) / 동부 5187(129°E) / 동해 5188(131°E).
BBox 중심 경도에서 가장 가까운 중앙자오선의 belt를 자동 선택해야 축척오차 < 0.1% 보장.
(틀린 belt 사용 시 0.147% = 1.4km당 2m 왜곡 — poc/verify_scale.py 실측)
"""
import numpy as np
from pyproj import Transformer

BELTS = [(5185, 125.0), (5186, 127.0), (5187, 129.0), (5188, 131.0)]
KOREA_LON_MIN, KOREA_LON_MAX = 124.0, 132.0


def pick_belt(lon_center):
    """BBox 중심 경도로 belt 자동 선택. -> (epsg, 중앙자오선, warnings)"""
    warnings = []
    if not (KOREA_LON_MIN <= lon_center <= KOREA_LON_MAX):
        warnings.append(
            f"BBox 중심 경도 {lon_center:.3f}°E가 한국 범위(124~132°E) 밖 — "
            f"가장 가까운 belt로 진행 (축척 보장 없음)")
    epsg, cm = min(BELTS, key=lambda b: abs(b[1] - lon_center))
    return epsg, cm, warnings
