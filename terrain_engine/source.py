"""GeoTIFF DEM 읽기 + BBox 클리핑. 스펙 §2 source 단위.

입력 GeoTIFF의 CRS는 무관 — 위경도 샘플 격자를 데이터셋 CRS로 변환해 샘플링한다.
반환 격자 규약: (grid, grid) 2D, row 0 = lat_min (남→북 오름차순).
"""
import numpy as np
import rasterio
from pyproj import Transformer
from scipy.interpolate import NearestNDInterpolator

from .errors import BBoxOutsideDemError

MAX_GRID = 500  # grid 상한 — 초과 시 자동 다운샘플 (스펙 §5)


def load_dem(path, bbox, grid=60):
    """GeoTIFF에서 bbox 영역을 grid x grid 위경도 격자로 샘플.

    -> (LO, LA, Z, warnings)  각각 (grid, grid) float64 배열
    """
    warnings = []
    if grid > MAX_GRID:
        warnings.append(f"grid {grid} > 상한 {MAX_GRID} — {MAX_GRID}로 다운샘플")
        grid = MAX_GRID
    lon_min, lat_min, lon_max, lat_max = bbox

    with rasterio.open(path) as ds:
        tf = Transformer.from_crs("EPSG:4326", ds.crs, always_xy=True)
        # BBox 네 모서리를 데이터셋 CRS로 변환해 범위 검사 (스펙 §5)
        cx, cy = tf.transform([lon_min, lon_max, lon_min, lon_max],
                              [lat_min, lat_min, lat_max, lat_max])
        b = ds.bounds
        if (min(cx) < b.left or max(cx) > b.right
                or min(cy) < b.bottom or max(cy) > b.top):
            raise BBoxOutsideDemError(
                f"BBox {bbox}가 DEM 범위 {tuple(b)} 밖")

        lons = np.linspace(lon_min, lon_max, grid)
        lats = np.linspace(lat_min, lat_max, grid)  # row 0 = lat_min
        LO, LA = np.meshgrid(lons, lats)
        xs, ys = tf.transform(LO.ravel(), LA.ravel())
        z = np.array([v[0] for v in ds.sample(zip(xs, ys))], dtype=np.float64)
        nodata = ds.nodata

    Z = z.reshape(grid, grid)
    mask = ~np.isfinite(Z)
    if nodata is not None:
        mask |= (Z == nodata)
    if mask.all():
        raise BBoxOutsideDemError("BBox 내 모든 픽셀이 NoData")
    if mask.any():
        warnings.append(f"NoData {int(mask.sum())}개 픽셀 — 최근접 보간으로 채움")
        interp = NearestNDInterpolator(np.argwhere(~mask), Z[~mask])
        Z[mask] = interp(np.argwhere(mask))
    return LO, LA, Z, warnings
