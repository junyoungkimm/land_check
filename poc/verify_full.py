"""
전체 검증 하네스 — 전국 다양한 실제 지형에서 '전체 파이프라인'을 끝까지 돌려
4개 출력(obj/stl/mesh.dxf/contour.dxf)이 모두 통과하는지 종합 확인.

단일 지역(서울) + 축척만 검증했던 것을 넘어, 서로 다른 belt·지형유형(도심/산지/
해안/평지/섬)에서 fetch→좌표변환(belt 자동선택)→삼각분할→등고선→export→재로드
전 과정을 실행하고 지역별 PASS/FAIL을 집계한다.
"""
import io
import math
import os
import urllib.request

import numpy as np
from PIL import Image
from scipy.spatial import Delaunay
from pyproj import Transformer, Geod
import trimesh
import ezdxf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

GEOD = Geod(ellps="WGS84")
BELTS = [(5185, 125.0), (5186, 127.0), (5187, 129.0), (5188, 131.0)]
TS = 256


def pick_belt(lon_center):
    return min(BELTS, key=lambda b: abs(b[1] - lon_center))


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
    arr = np.asarray(Image.open(io.BytesIO(data)).convert("RGB"), dtype=np.float64)
    return (arr[:, :, 0] * 256.0 + arr[:, :, 1] + arr[:, :, 2] / 256.0) - 32768.0


def run_pipeline(name, bbox, out_dir, grid=60, interval=10, major_every=5, zoom=14):
    """전체 파이프라인 실행 + 검증. 지역별 메트릭 dict 반환."""
    lon_min, lat_min, lon_max, lat_max = bbox
    os.makedirs(out_dir, exist_ok=True)

    # --- 1. 실제 DEM 타일 fetch + 모자이크 ---
    tx0, ty0 = deg2num(lat_max, lon_min, zoom)
    tx1, ty1 = deg2num(lat_min, lon_max, zoom)
    xa, xb = int(math.floor(tx0)), int(math.floor(tx1))
    ya, yb = int(math.floor(ty0)), int(math.floor(ty1))
    mosaic = np.zeros(((yb - ya + 1) * TS, (xb - xa + 1) * TS), dtype=np.float64)
    for ty in range(ya, yb + 1):
        for tx in range(xa, xb + 1):
            mosaic[(ty - ya) * TS:(ty - ya + 1) * TS,
                   (tx - xa) * TS:(tx - xa + 1) * TS] = fetch_tile(zoom, tx, ty)
    H, W = mosaic.shape
    lat_nw, lon_nw = num2deg(xa, ya, zoom)
    lat_se, lon_se = num2deg(xb + 1, yb + 1, zoom)

    # --- 2. 클리핑 + 서브샘플 ---
    lons = np.linspace(lon_min, lon_max, grid)
    lats = np.linspace(lat_min, lat_max, grid)
    P_lon, P_lat, P_z = [], [], []
    for la in lats:
        for lo in lons:
            col = min(max(int(round((lo - lon_nw) / (lon_se - lon_nw) * W - 0.5)), 0), W - 1)
            row = min(max(int(round((la - lat_nw) / (lat_se - lat_nw) * H - 0.5)), 0), H - 1)
            P_lon.append(lo); P_lat.append(la); P_z.append(mosaic[row, col])
    P_lon, P_lat, P_z = np.array(P_lon), np.array(P_lat), np.array(P_z)

    # --- 3. 좌표변환 (belt 자동선택) ---
    lon_c = (lon_min + lon_max) / 2
    epsg, cm = pick_belt(lon_c)
    tf = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    X, Y = map(np.asarray, tf.transform(P_lon, P_lat))
    Xl, Yl = X - X.min(), Y - Y.min()

    # --- 4. 삼각분할 + 3D export ---
    tri = Delaunay(np.column_stack([Xl, Yl]))
    verts = np.column_stack([Xl, Yl, P_z])
    mesh = trimesh.Trimesh(vertices=verts, faces=tri.simplices, process=False)
    mesh.export(f"{out_dir}/terrain.obj")
    mesh.export(f"{out_dir}/terrain.stl")
    d = ezdxf.new("R2010"); d.header["$INSUNITS"] = 6
    for f in tri.simplices:
        p = [tuple(verts[i]) for i in f]
        d.modelspace().add_3dface([p[0], p[1], p[2], p[2]])
    d.saveas(f"{out_dir}/terrain_mesh.dxf")

    # --- 5. 등고선 export ---
    Zg = P_z.reshape(grid, grid)
    Xg, Yg = Xl.reshape(grid, grid), Yl.reshape(grid, grid)
    zmin, zmax = float(P_z.min()), float(P_z.max())
    lo_l = math.floor(zmin / interval) * interval
    hi_l = math.ceil(zmax / interval) * interval
    levels = [float(l) for l in np.arange(lo_l, hi_l + interval, interval) if zmin < l < zmax]
    n_poly = 0
    cd = ezdxf.new("R2010"); cd.header["$INSUNITS"] = 6
    cd.layers.add("CONTOUR_MINOR", color=8); cd.layers.add("CONTOUR_MAJOR", color=1)
    contour_elevs = []
    if levels:
        cs = plt.contour(Xg, Yg, Zg, levels=levels)
        for level, segs in zip(cs.levels, cs.allsegs):
            layer = "CONTOUR_MAJOR" if round(level / interval) % major_every == 0 else "CONTOUR_MINOR"
            for seg in segs:
                if len(seg) < 2:
                    continue
                pl = cd.modelspace().add_lwpolyline([(float(x), float(y)) for x, y in seg])
                pl.dxf.layer = layer; pl.dxf.elevation = float(level)
                n_poly += 1; contour_elevs.append(level)
        plt.close("all")
    cd.saveas(f"{out_dir}/terrain_contour.dxf")

    # --- 6. 검증 ---
    # (a) 축척: 투영거리 vs 측지거리
    _, _, g_EW = GEOD.inv(lon_min, lat_min, lon_max, lat_min)
    _, _, g_NS = GEOD.inv(lon_min, lat_min, lon_min, lat_max)
    p_EW = math.hypot(X[grid - 1] - X[0], Y[grid - 1] - Y[0])
    p_NS = math.hypot(X[(grid - 1) * grid] - X[0], Y[(grid - 1) * grid] - Y[0])
    err = max(abs((p_EW - g_EW) / g_EW), abs((p_NS - g_NS) / g_NS)) * 100
    # (b) 단위
    unit_ok = 50 < Xl.max() < 100000
    # (c) 4개 파일 재로드
    try:
        trimesh.load(f"{out_dir}/terrain.obj"); trimesh.load(f"{out_dir}/terrain.stl")
        ezdxf.readfile(f"{out_dir}/terrain_mesh.dxf")
        cc = ezdxf.readfile(f"{out_dir}/terrain_contour.dxf")
        reload_ok = True
        c_elevs = [e.dxf.elevation for e in cc.modelspace() if e.dxftype() == "LWPOLYLINE"]
    except Exception:
        reload_ok = False; c_elevs = []
    # (d) 등고선 높이가 DEM 범위 내
    contour_ok = (not c_elevs) or (min(c_elevs) >= zmin - 1 and max(c_elevs) <= zmax + 1)

    passed = err < 0.1 and unit_ok and reload_ok and contour_ok
    return dict(name=name, epsg=epsg, relief=zmax - zmin, zmin=zmin, zmax=zmax,
                tris=len(tri.simplices), contours=n_poly, err=err,
                unit_ok=unit_ok, reload_ok=reload_ok, contour_ok=contour_ok, passed=passed)


# 전국 대표 지형 (belt·지형유형 다양화). BBox 약 1.4km x 1.2km
D_LON, D_LAT = 0.016, 0.011
SITES = [
    ("백령도(서부belt·섬)",   124.71, 37.96),
    ("김제평야(중부·평지)",    126.88, 35.80),
    ("서울남산(중부·도심)",    126.98, 37.55),
    ("제주한라산(중부·산지)",  126.53, 33.37),
    ("설악산(동부·고산)",      128.47, 38.12),
    ("부산해운대(동부·해안)",  129.16, 35.16),
    ("울릉도(동해belt·섬)",   130.90, 37.50),
]

print("=" * 92)
print("전체 검증 — 전국 7개 지형에서 전체 파이프라인(fetch→변환→메쉬→등고선→export→재로드)")
print("=" * 92)
print(f"{'지역':<22}{'belt':>6}{'고저차':>8}{'삼각형':>8}{'등고선':>7}{'축척오차':>10}"
      f"{'단위':>5}{'재로드':>6}{'등고선✓':>7}{'판정':>7}")
print("-" * 92)
results = []
for name, lon, lat in SITES:
    bbox = (lon - D_LON / 2, lat - D_LAT / 2, lon + D_LON / 2, lat + D_LAT / 2)
    slug = name.split("(")[0]
    try:
        r = run_pipeline(name, bbox, f"poc/out_full/{slug}")
    except Exception as e:
        print(f"{name:<22}  ERROR: {type(e).__name__}: {e}")
        results.append(dict(name=name, passed=False)); continue
    results.append(r)
    print(f"{r['name']:<22}{r['epsg']:>6}{r['relief']:>7.0f}m{r['tris']:>8}{r['contours']:>7}"
          f"{r['err']:>9.4f}%{'OK' if r['unit_ok'] else 'X':>5}"
          f"{'OK' if r['reload_ok'] else 'X':>6}{'OK' if r['contour_ok'] else 'X':>7}"
          f"{'PASS' if r['passed'] else 'FAIL':>7}")

print("-" * 92)
n_pass = sum(1 for r in results if r.get("passed"))
worst_err = max((r["err"] for r in results if "err" in r), default=float("nan"))
print(f"종합: {n_pass}/{len(SITES)} 지역 PASS | 최대 축척오차 {worst_err:.4f}% | "
      f"{'전체 검증 통과 ✅' if n_pass == len(SITES) else '일부 실패 — 확인 필요'}")
print("=" * 92)
