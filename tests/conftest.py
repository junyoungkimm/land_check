"""네트워크 없이 source/convert를 테스트하기 위한 합성 GeoTIFF fixture.

남산 일대 좌표에 가우시안 언덕(고도 50~250m)을 얹은 EPSG:4326 GeoTIFF.
BBOX(테스트 대상 영역)보다 사방으로 넉넉히 크게 만들어 클리핑을 검증한다.
"""
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_bounds

# 테스트에서 공용으로 쓰는 잘라낼 영역 (남산 PoC와 동일 크기: 약 1.4km x 1.2km)
BBOX = (126.9800, 37.5450, 126.9960, 37.5560)

# DEM 전체 범위 — BBOX보다 큼
DEM_WEST, DEM_SOUTH, DEM_EAST, DEM_NORTH = 126.970, 37.535, 127.006, 37.566
NODATA = -9999.0


def write_synthetic_dem(path, punch_hole=False):
    """가우시안 언덕 GeoTIFF 작성. punch_hole=True면 BBOX 내부에 NoData 구멍."""
    W = H = 200
    lons = np.linspace(DEM_WEST, DEM_EAST, W)
    lats = np.linspace(DEM_NORTH, DEM_SOUTH, H)  # row 0 = north (GeoTIFF 관례)
    LO, LA = np.meshgrid(lons, lats)
    z = 50.0 + 200.0 * np.exp(
        -(((LO - 126.988) / 0.006) ** 2 + ((LA - 37.5505) / 0.004) ** 2))
    if punch_hole:
        z[95:105, 95:105] = NODATA  # DEM 중앙부(BBOX 내부)에 10x10 구멍
    tr = from_bounds(DEM_WEST, DEM_SOUTH, DEM_EAST, DEM_NORTH, W, H)
    with rasterio.open(path, "w", driver="GTiff", height=H, width=W, count=1,
                       dtype="float64", crs="EPSG:4326", transform=tr,
                       nodata=NODATA) as ds:
        ds.write(z, 1)
    return str(path)


def write_flat_dem(path, z=50.0):
    """고도 일정(평지) GeoTIFF — 자동 지형선택(auto_terrain) flat 판정 테스트용."""
    W = H = 200
    arr = np.full((H, W), float(z))
    tr = from_bounds(DEM_WEST, DEM_SOUTH, DEM_EAST, DEM_NORTH, W, H)
    with rasterio.open(path, "w", driver="GTiff", height=H, width=W, count=1,
                       dtype="float64", crs="EPSG:4326", transform=tr,
                       nodata=NODATA) as ds:
        ds.write(arr, 1)
    return str(path)


@pytest.fixture(scope="session")
def synthetic_dem(tmp_path_factory):
    return write_synthetic_dem(tmp_path_factory.mktemp("dem") / "synthetic.tif")


@pytest.fixture()
def synthetic_dem_with_hole(tmp_path):
    return write_synthetic_dem(tmp_path / "holes.tif", punch_hole=True)


# 합성 건물/지적 (BBOX 내부, EPSG:4326). 약 88m×111m 사각형.
SYN_BUILDINGS = [
    {"footprint": [(126.986, 37.549), (126.987, 37.549),
                   (126.987, 37.550), (126.986, 37.550)], "levels": 4},
    {"footprint": [(126.988, 37.551), (126.989, 37.551),
                   (126.989, 37.552), (126.988, 37.552)], "height": 12.0},
    {"footprint": [(126.990, 37.553), (126.991, 37.553),
                   (126.991, 37.554), (126.990, 37.554)]},  # 높이 정보 없음
]
SYN_CADASTRE = [
    {"boundary": [(126.986, 37.549), (126.987, 37.549),
                  (126.987, 37.550), (126.986, 37.550)], "jibun": "31-8대"},
    {"boundary": [(126.988, 37.551), (126.989, 37.551),
                  (126.989, 37.552), (126.988, 37.552)], "jibun": "31-9대"},
]

# 합성 피복 (BBOX 서/동 절반을 각각 덮음, EPSG:4326)
SYN_LANDCOVER = [
    {"class": "road", "rings": [[(126.9800, 37.5450), (126.9880, 37.5450),
                                 (126.9880, 37.5560), (126.9800, 37.5560)]]},
    {"class": "green", "rings": [[(126.9880, 37.5450), (126.9960, 37.5450),
                                  (126.9960, 37.5560), (126.9880, 37.5560)]]},
]
