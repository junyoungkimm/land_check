"""지형 격자에서 임의 위경도 지점의 고도를 샘플. 스펙 §2 drape 단위.

건물 기저·지적 드레이프에 사용. grid는 Z.shape에서 유도(MAX_GRID 클램프 안전),
bbox 밖은 경계값으로 clip(선형 외삽 위험 방지).
"""
import numpy as np
from scipy.interpolate import RegularGridInterpolator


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
