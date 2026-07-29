"""terrain_engine 패키지 수용 테스트 — 전국 7개 지형 실측 재검증.

poc/verify_full.py(단일 스크립트 PoC)와 동일한 지역·기준을 패키지 공개 API
(fetch_terrarium + convert)로 실행해 재구성 과정에서 회귀가 없음을 입증한다.
판정 기준(스펙 §4): 축척오차<0.1% / 단위=미터 / 4개 파일 재로드 / 등고선 DEM 범위 내.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ezdxf
import trimesh

from terrain_engine import Options, convert
from terrain_engine.sources.terrarium import fetch_terrarium

# poc/verify_full.py와 동일한 전국 대표 지형
D_LON, D_LAT = 0.016, 0.011
SITES = [
    ("백령도(서부belt·섬)",   124.71, 37.96, 5185),
    ("김제평야(중부·평지)",    126.88, 35.80, 5186),
    ("서울남산(중부·도심)",    126.98, 37.55, 5186),
    ("제주한라산(중부·산지)",  126.53, 33.37, 5186),
    ("설악산(동부·고산)",      128.47, 38.12, 5187),
    ("부산해운대(동부·해안)",  129.16, 35.16, 5187),
    ("울릉도(동해belt·섬)",   130.90, 37.50, 5188),
]


def verify_site(name, lon, lat, expected_epsg):
    bbox = (lon - D_LON / 2, lat - D_LAT / 2, lon + D_LON / 2, lat + D_LAT / 2)
    out_dir = f"poc/out_engine/{name.split('(')[0]}"
    os.makedirs(out_dir, exist_ok=True)

    dem = fetch_terrarium(bbox, f"{out_dir}/dem.tif")
    report = convert(dem, bbox, Options(out_dir=out_dir))

    # 재로드 무결성 + 등고선 고도 범위
    try:
        trimesh.load(report.files["obj"])
        trimesh.load(report.files["stl"])
        ezdxf.readfile(report.files["mesh_dxf"])
        cdoc = ezdxf.readfile(report.files["contour_dxf"])
        reload_ok = True
        elevs = [e.dxf.elevation for e in cdoc.modelspace()
                 if e.dxftype() == "LWPOLYLINE"]
    except Exception:
        reload_ok, elevs = False, []
    # 등고선 고도가 한국 지형에서 물리적으로 가능한 범위인지 (한라산 1950m < 3000m)
    contour_ok = not elevs or (-500.0 < min(elevs) and max(elevs) < 3000.0)

    belt_ok = report.epsg == expected_epsg
    passed = (report.passed and reload_ok and contour_ok and belt_ok)
    return report, reload_ok, passed


print("=" * 96)
print("terrain_engine 수용 테스트 — 전국 7개 지형 (fetch_terrarium → convert → 재로드)")
print("=" * 96)
print(f"{'지역':<22}{'belt':>6}{'점':>7}{'삼각형':>8}{'등고선':>7}{'축척오차':>10}"
      f"{'단위':>5}{'재로드':>6}{'판정':>7}")
print("-" * 96)
n_pass, worst = 0, 0.0
for name, lon, lat, expected_epsg in SITES:
    try:
        r, reload_ok, passed = verify_site(name, lon, lat, expected_epsg)
    except Exception as e:
        print(f"{name:<22}  ERROR: {type(e).__name__}: {e}")
        continue
    n_pass += passed
    worst = max(worst, r.scale_error_pct)
    print(f"{name:<22}{r.epsg:>6}{r.n_points:>7}{r.n_triangles:>8}{r.n_contours:>7}"
          f"{r.scale_error_pct:>9.4f}%{'OK' if r.unit_ok else 'X':>5}"
          f"{'OK' if reload_ok else 'X':>6}{'PASS' if passed else 'FAIL':>7}")
print("-" * 96)
print(f"종합: {n_pass}/{len(SITES)} PASS | 최대 축척오차 {worst:.4f}% | "
      f"{'전체 통과 ✅' if n_pass == len(SITES) else '실패 — 회귀 조사 필요'}")
print("=" * 96)
sys.exit(0 if n_pass == len(SITES) else 1)
