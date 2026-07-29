"""검증용 DEM 소스 — AWS Open Terrain Tiles (terrarium, 무인증, ~30m급).

스펙 §1: 데이터 소스는 pluggable. fetch_terrarium()이 GeoTIFF를 생성해
convert()에 넣으면 되고, 출시 단계에서는 국가 5m GeoTIFF로 교체한다.

타일은 웹메르카토르(EPSG:3857) 격자에 정확히 정렬되므로 GeoTIFF도 3857로
작성한다 — 위경도 근사 없이 정확하고, source.load_dem의 CRS 변환 경로를 그대로 쓴다.
"""
import io
import math
import urllib.request

import numpy as np
import rasterio
from PIL import Image
from rasterio.transform import from_bounds

TILE_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
TILE_SIZE = 256
ORIGIN_3857 = 20037508.342789244  # 웹메르카토르 반폭(m)


def decode_terrarium(png_bytes):
    """terrarium PNG -> 고도(m) 배열. elevation = (R*256 + G + B/256) - 32768."""
    arr = np.asarray(Image.open(io.BytesIO(png_bytes)).convert("RGB"),
                     dtype=np.float64)
    return (arr[:, :, 0] * 256.0 + arr[:, :, 1] + arr[:, :, 2] / 256.0) - 32768.0


def tile_bounds_3857(x, y, z):
    """슬리피맵 타일 (x, y, z)의 EPSG:3857 경계. -> (left, bottom, right, top)"""
    n = 2 ** z
    size = 2.0 * ORIGIN_3857 / n
    return (-ORIGIN_3857 + x * size, ORIGIN_3857 - (y + 1) * size,
            -ORIGIN_3857 + (x + 1) * size, ORIGIN_3857 - y * size)


def _deg2num(lat, lon, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    latr = math.radians(lat)
    y = (1.0 - math.log(math.tan(latr) + 1.0 / math.cos(latr)) / math.pi) / 2.0 * n
    return x, y


def _fetch_tile(z, x, y):
    req = urllib.request.Request(TILE_URL.format(z=z, x=x, y=y),
                                 headers={"User-Agent": "terrain-engine"})
    return decode_terrarium(urllib.request.urlopen(req, timeout=30).read())


def fetch_terrarium(bbox, out_path, zoom=14):
    """bbox를 덮는 terrarium 타일을 받아 EPSG:3857 GeoTIFF로 저장. -> out_path"""
    lon_min, lat_min, lon_max, lat_max = bbox
    tx0, ty0 = _deg2num(lat_max, lon_min, zoom)  # NW 모서리
    tx1, ty1 = _deg2num(lat_min, lon_max, zoom)  # SE 모서리
    xa, xb = int(math.floor(tx0)), int(math.floor(tx1))
    ya, yb = int(math.floor(ty0)), int(math.floor(ty1))

    H = (yb - ya + 1) * TILE_SIZE
    W = (xb - xa + 1) * TILE_SIZE
    mosaic = np.zeros((H, W), dtype=np.float64)
    for ty in range(ya, yb + 1):
        for tx in range(xa, xb + 1):
            mosaic[(ty - ya) * TILE_SIZE:(ty - ya + 1) * TILE_SIZE,
                   (tx - xa) * TILE_SIZE:(tx - xa + 1) * TILE_SIZE] = \
                _fetch_tile(zoom, tx, ty)

    left, _, _, top = tile_bounds_3857(xa, ya, zoom)
    _, bottom, right, _ = tile_bounds_3857(xb, yb, zoom)
    tr = from_bounds(left, bottom, right, top, W, H)
    with rasterio.open(out_path, "w", driver="GTiff", height=H, width=W,
                       count=1, dtype="float64", crs="EPSG:3857",
                       transform=tr) as ds:
        ds.write(mosaic, 1)
    return out_path
