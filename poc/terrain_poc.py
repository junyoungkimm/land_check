"""
Phase 1 PoC — 지형 데이터 자동 추출 & 3D/CAD 변환 파이프라인 실동작 검증.

목표: 하드코딩한 한국 BBox(위경도) -> 실제 DEM -> 좌표변환(EPSG:5186) ->
      딜로니 삼각분할 -> 3D 메쉬 -> DXF/OBJ/STL export.
핵심 검증: CAD에서 열었을 때 축척이 실제 지형과 1:1로 맞는가? (단위 = 미터)

DEM 소스: AWS Open Terrain Tiles (terrarium, 인증 불필요, 전세계 커버, ~30m급).
          국가 5m DEM으로 교체 가능하나 파이프라인/축척 검증에는 동일하게 동작.
"""
import io
import math
import urllib.request

import numpy as np
from PIL import Image
from scipy.spatial import Delaunay
from pyproj import Transformer, Geod
import trimesh
import ezdxf

# ---------------------------------------------------------------------------
# 0. 입력: 하드코딩된 한국 BBox (서울 남산 일대 — 뚜렷한 고저차)
#    EPSG:4326 (위경도, WGS84)
# ---------------------------------------------------------------------------
LON_MIN, LAT_MIN = 126.9800, 37.5450
LON_MAX, LAT_MAX = 126.9960, 37.5560   # 약 1.4km(E-W) x 1.2km(N-S)
ZOOM = 14                               # terrarium 타일 줌레벨
GRID = 60                               # 최종 격자 해상도(GRIDxGRID 점) — DXF 가독성 위해 서브샘플
EPSG_TARGET = 5186                      # 한국 중부원점 평면직각좌표계 (Korea 2000 Central Belt)
CONTOUR_INTERVAL = 10                   # 등고선 간격(m) — 주곡선
MAJOR_EVERY = 5                         # N번째마다 계곡선(굵은 등고선). 10m*5 = 50m 계곡선

OUT_DIR = "poc/out"
import os
os.makedirs(OUT_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. terrarium 타일 인덱스 계산 & 다운로드 -> 실제 고도 격자 조립
# ---------------------------------------------------------------------------
def deg2num(lat, lon, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    latr = math.radians(lat)
    y = (1.0 - math.log(math.tan(latr) + 1 / math.cos(latr)) / math.pi) / 2.0 * n
    return x, y


def num2deg(x, y, z):
    n = 2 ** z
    lon = x / n * 360.0 - 180.0
    latr = math.atan(math.sinh(math.pi * (1 - 2 * y / n)))
    return math.degrees(latr), lon


def fetch_tile(z, x, y):
    url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
    req = urllib.request.Request(url, headers={"User-Agent": "terrain-poc"})
    data = urllib.request.urlopen(req, timeout=30).read()
    img = Image.open(io.BytesIO(data)).convert("RGB")
    arr = np.asarray(img, dtype=np.float64)
    # terrarium: elevation(m) = (R*256 + G + B/256) - 32768
    elev = (arr[:, :, 0] * 256.0 + arr[:, :, 1] + arr[:, :, 2] / 256.0) - 32768.0
    return elev  # (256,256), row0 = north edge


tx0, ty0 = deg2num(LAT_MAX, LON_MIN, ZOOM)   # NW corner
tx1, ty1 = deg2num(LAT_MIN, LON_MAX, ZOOM)   # SE corner
xa, xb = int(math.floor(tx0)), int(math.floor(tx1))
ya, yb = int(math.floor(ty0)), int(math.floor(ty1))
print(f"[1] 타일 범위 z={ZOOM}: x {xa}..{xb}, y {ya}..{yb}  "
      f"({(xb-xa+1)*(yb-ya+1)}개 타일 다운로드)")

TS = 256
mosaic = np.zeros(((yb - ya + 1) * TS, (xb - xa + 1) * TS), dtype=np.float64)
for ty in range(ya, yb + 1):
    for tx in range(xa, xb + 1):
        elev = fetch_tile(ZOOM, tx, ty)
        r0 = (ty - ya) * TS
        c0 = (tx - xa) * TS
        mosaic[r0:r0 + TS, c0:c0 + TS] = elev
print(f"    모자이크 크기: {mosaic.shape}, 고도 범위: "
      f"{mosaic.min():.1f}m ~ {mosaic.max():.1f}m")

# 모자이크의 지리 범위(위경도) — 픽셀 중심 기준 매핑
lat_nw, lon_nw = num2deg(xa, ya, ZOOM)          # 모자이크 좌상단 픽셀의 NW
lat_se, lon_se = num2deg(xb + 1, yb + 1, ZOOM)  # 모자이크 우하단 픽셀의 SE
H, W = mosaic.shape


def pixel_to_lonlat(col, row):
    lon = lon_nw + (col + 0.5) / W * (lon_se - lon_nw)
    lat = lat_nw + (row + 0.5) / H * (lat_se - lat_nw)
    return lon, lat


# ---------------------------------------------------------------------------
# 2. BBox 클리핑 + 서브샘플 -> (lon, lat, elev) 점 목록
# ---------------------------------------------------------------------------
lons = np.linspace(LON_MIN, LON_MAX, GRID)
lats = np.linspace(LAT_MIN, LAT_MAX, GRID)
pts_lon, pts_lat, pts_z = [], [], []
for la in lats:
    for lo in lons:
        col = (lo - lon_nw) / (lon_se - lon_nw) * W - 0.5
        row = (la - lat_nw) / (lat_se - lat_nw) * H - 0.5
        ci = min(max(int(round(col)), 0), W - 1)
        ri = min(max(int(round(row)), 0), H - 1)
        pts_lon.append(lo)
        pts_lat.append(la)
        pts_z.append(mosaic[ri, ci])
pts_lon = np.array(pts_lon)
pts_lat = np.array(pts_lat)
pts_z = np.array(pts_z)
print(f"[2] 클리핑/서브샘플: {GRID}x{GRID} = {len(pts_z)} 점, "
      f"고도 {pts_z.min():.1f}~{pts_z.max():.1f}m")


# ---------------------------------------------------------------------------
# 3. 좌표계 변환: EPSG:4326 (위경도) -> EPSG:5186 (미터, 중부원점)
# ---------------------------------------------------------------------------
tf = Transformer.from_crs("EPSG:4326", f"EPSG:{EPSG_TARGET}", always_xy=True)
X, Y = tf.transform(pts_lon, pts_lat)
X = np.asarray(X)
Y = np.asarray(Y)
# 로컬 원점 이동(CAD에서 다루기 쉽게) — 축척에는 영향 없음
X0, Y0 = X.min(), Y.min()
Xl, Yl = X - X0, Y - Y0
print(f"[3] EPSG:4326 -> EPSG:{EPSG_TARGET} 변환 완료")
print(f"    투영 좌표 원점(절대): X0={X0:.2f}, Y0={Y0:.2f} (m)")
print(f"    로컬 범위: X 0~{Xl.max():.2f}m, Y 0~{Yl.max():.2f}m")


# ---------------------------------------------------------------------------
# 4. 딜로니 삼각분할 -> 3D 메쉬
# ---------------------------------------------------------------------------
xy = np.column_stack([Xl, Yl])
tri = Delaunay(xy)
verts = np.column_stack([Xl, Yl, pts_z])
faces = tri.simplices
mesh = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
print(f"[4] 딜로니 삼각분할: 정점 {len(verts)}, 삼각형 {len(faces)}")


# ---------------------------------------------------------------------------
# 5. Export: OBJ / STL / DXF
# ---------------------------------------------------------------------------
mesh.export(f"{OUT_DIR}/terrain.obj")
mesh.export(f"{OUT_DIR}/terrain.stl")

# 5-1. 3D 메쉬 DXF (3DFACE)
doc = ezdxf.new("R2010")
doc.header["$INSUNITS"] = 6   # 6 = meters
msp = doc.modelspace()
for f in faces:
    p = [tuple(verts[i]) for i in f]
    msp.add_3dface([p[0], p[1], p[2], p[2]])
doc.saveas(f"{OUT_DIR}/terrain_mesh.dxf")

# 5-2. 2D 등고선 DXF — matplotlib(marching squares)로 평면 미터 좌표에서 추출
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

Xg = Xl.reshape(GRID, GRID)
Yg = Yl.reshape(GRID, GRID)
Zg = pts_z.reshape(GRID, GRID)
zmin, zmax = float(pts_z.min()), float(pts_z.max())
lo = math.floor(zmin / CONTOUR_INTERVAL) * CONTOUR_INTERVAL
hi = math.ceil(zmax / CONTOUR_INTERVAL) * CONTOUR_INTERVAL
levels = [float(l) for l in np.arange(lo, hi + CONTOUR_INTERVAL, CONTOUR_INTERVAL)
          if zmin <= l <= zmax]
cs = plt.contour(Xg, Yg, Zg, levels=levels)

cdoc = ezdxf.new("R2010")
cdoc.header["$INSUNITS"] = 6
cmsp = cdoc.modelspace()
cdoc.layers.add("CONTOUR_MINOR", color=8)   # 주곡선(가는 선)
cdoc.layers.add("CONTOUR_MAJOR", color=1)   # 계곡선(굵은 선)
n_poly, n_vert = 0, 0
for level, segs in zip(cs.levels, cs.allsegs):
    is_major = (round(level / CONTOUR_INTERVAL) % MAJOR_EVERY == 0)
    layer = "CONTOUR_MAJOR" if is_major else "CONTOUR_MINOR"
    for seg in segs:
        if len(seg) < 2:
            continue
        pl = cmsp.add_lwpolyline([(float(x), float(y)) for x, y in seg])
        pl.dxf.layer = layer
        pl.dxf.elevation = float(level)     # 등고선이 놓인 높이(m)
        n_poly += 1
        n_vert += len(seg)
plt.close("all")
cdoc.saveas(f"{OUT_DIR}/terrain_contour.dxf")

print(f"[5] Export 완료: terrain.obj / terrain.stl / terrain_mesh.dxf / terrain_contour.dxf")
print(f"    등고선: 간격 {CONTOUR_INTERVAL}m, 레벨 {len(levels)}개 "
      f"({int(min(levels))}~{int(max(levels))}m), 폴리라인 {n_poly}개 / 정점 {n_vert}개")


# ---------------------------------------------------------------------------
# 6. 축척(스케일) 1:1 검증 — 여기가 진짜 리스크 지점
#    투영 좌표계상 거리 vs 지구 타원체상 실제 측지 거리(pyproj Geod) 비교
# ---------------------------------------------------------------------------
geod = Geod(ellps="WGS84")
# (a) BBox 하단 변(E-W) 실제 지상거리
_, _, dist_EW = geod.inv(LON_MIN, LAT_MIN, LON_MAX, LAT_MIN)
# (b) BBox 좌측 변(N-S) 실제 지상거리
_, _, dist_NS = geod.inv(LON_MIN, LAT_MIN, LON_MIN, LAT_MAX)

# 투영 좌표계에서 같은 두 변의 거리
proj_EW = math.hypot(X[GRID - 1] - X[0], Y[GRID - 1] - Y[0])          # 첫 행: lon_min->lon_max @ lat_min
idx_topleft = (GRID - 1) * GRID
proj_NS = math.hypot(X[idx_topleft] - X[0], Y[idx_topleft] - Y[0])    # 첫 열: lat_min->lat_max @ lon_min

err_EW = (proj_EW - dist_EW) / dist_EW * 100
err_NS = (proj_NS - dist_NS) / dist_NS * 100

# (c) 임의의 대각선 두 점: 투영 유클리드 거리 vs 측지 거리
i, j = 0, len(pts_z) - 1
_, _, geo_diag = geod.inv(pts_lon[i], pts_lat[i], pts_lon[j], pts_lat[j])
proj_diag = math.hypot(X[j] - X[i], Y[j] - Y[i])
err_diag = (proj_diag - geo_diag) / geo_diag * 100

print("\n" + "=" * 64)
print("[6] 축척 1:1 검증 (투영거리 vs 실제 지상거리)")
print("=" * 64)
print(f"  동-서 변:  투영 {proj_EW:9.3f} m | 실제 {dist_EW:9.3f} m | 오차 {err_EW:+.4f}%")
print(f"  남-북 변:  투영 {proj_NS:9.3f} m | 실제 {dist_NS:9.3f} m | 오차 {err_NS:+.4f}%")
print(f"  대각선:    투영 {proj_diag:9.3f} m | 실제 {geo_diag:9.3f} m | 오차 {err_diag:+.4f}%")

# 단위 sanity: 로컬좌표가 '도(degree)'가 아니라 '미터'인지 (건물 수십km 날아감 버그 탐지)
span_x_m = Xl.max()
unit_ok = 100 < span_x_m < 100000   # 이 BBox는 수백m~1km대여야 정상
worst = max(abs(err_EW), abs(err_NS), abs(err_diag))
print("-" * 64)
print(f"  단위 검사: 로컬 X폭 = {span_x_m:.1f} m  -> {'OK(미터 단위 정상)' if unit_ok else 'FAIL(단위 오류!)'}")
print(f"  최대 축척오차: {worst:.4f}%  -> {'PASS (건축 실무 허용 오차 이내)' if worst < 0.1 else 'CHECK'}")
print("=" * 64)
