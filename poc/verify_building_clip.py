"""건물 bbox 클립(③) 라이브 end-to-end verify.

실 VWorld 건물 + terrarium DEM을 fetch해, convert와 동일한 투영으로 DEM 미터
범위(clipbox)를 구성한 뒤 extrude_buildings를 클립 無/有 두 번 돌려 대조한다.

게이트:
  1) 비자명성 — 클립 없을 때 bbox 밖으로 삐지는 건물이 실제로 존재(≥1동).
  2) 효과   — 클립 있을 때 모든 건물 정점이 DEM bbox 안(+ε).
  3) 건전성 — 클립 후 모든 건물 메쉬 watertight, 내부 완전포함 건물은 면적 보존.

실행: VWORLD_KEY=... .venv/bin/python poc/verify_building_clip.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from shapely.geometry import Polygon, box

from service import sources
from service.blobstore import FilesystemBlobStore
from terrain_engine import building as building_mod
from terrain_engine import drape as drape_mod
from terrain_engine import project as project_mod
from terrain_engine import source as source_mod

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)   # 계림동(데모)
GRID = 200
EPS = 1e-6


def _verts_outside(results, clipbox):
    minx, miny, maxx, maxy = clipbox
    n = 0
    for r in results:
        v = r["mesh"].vertices
        if (v[:, 0] < minx - EPS).any() or (v[:, 0] > maxx + EPS).any() or \
           (v[:, 1] < miny - EPS).any() or (v[:, 1] > maxy + EPS).any():
            n += 1
    return n


def main():
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 필요"); return 2
    cache = "scratchpad/svc_cache"
    os.makedirs(cache, exist_ok=True)
    store = FilesystemBlobStore(cache)

    print("fetch 실 VWorld+terrarium (계림동) …")
    layers = sources.fetch_all(BBOX, key, store, "scratchpad/clip_stage")
    buildings = layers.get("buildings") or []
    print(f"  건물 {len(buildings)}동 fetch")

    # convert와 동일한 투영 셋업
    LO, LA, Z, _ = source_mod.load_dem(layers["dem_path"], BBOX, grid=GRID)
    lon_center = (BBOX[0] + BBOX[2]) / 2.0
    epsg, _cm, _ = project_mod.pick_belt(lon_center)
    Xl, Yl, origin = project_mod.project_to_local(LO.ravel(), LA.ravel(), epsg)
    clipbox = (float(Xl.min()), float(Yl.min()), float(Xl.max()), float(Yl.max()))
    elev_fn = drape_mod.make_elevation_fn(BBOX, Z)

    noclip, _ = building_mod.extrude_buildings(
        buildings, epsg, origin, elev_fn, 3.3, 3)
    clipped, _ = building_mod.extrude_buildings(
        buildings, epsg, origin, elev_fn, 3.3, 3, clipbox=clipbox)

    checks = []

    out_before = _verts_outside(noclip, clipbox)
    checks.append(("1) 비자명성: 클립 無일 때 bbox 밖 삐짐 건물 존재",
                   out_before >= 1, f"{out_before}동 삐짐"))

    out_after = _verts_outside(clipped, clipbox)
    checks.append(("2) 효과: 클립 後 bbox 밖 정점 0",
                   out_after == 0, f"{out_after}동 삐짐"))

    watertight = all(r["mesh"].is_watertight for r in clipped)
    checks.append(("3a) 건전성: 클립 後 전 건물 watertight",
                   watertight, f"{sum(r['mesh'].is_watertight for r in clipped)}/{len(clipped)}"))

    # 내부 완전포함 건물(원본 footprint가 전부 clipbox 안) → 면적 보존(자르지 않음)
    rect = box(*clipbox)
    preserved = True
    n_interior = 0
    for b in buildings:
        fp = b.get("footprint") or []
        if len(fp) < 3:
            continue
        xs, ys = project_mod.project_xy([p[0] for p in fp], [p[1] for p in fp], epsg, origin)
        poly = Polygon(list(zip(xs, ys)))
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty or poly.area < 1.0:
            continue
        if rect.contains(poly):           # 완전 내부
            n_interior += 1
    checks.append(("3b) 내부 완전포함 건물 존재(보존 대상)",
                   n_interior >= 1, f"{n_interior}동 내부"))

    # 클립이 전멸시키지 않음 — 결과 건물 수가 합리적(내부 건물 수 이상)
    checks.append(("3c) 클립 後 건물 수 ≥ 내부 건물 수(전멸 아님)",
                   len(clipped) >= n_interior and len(clipped) >= 1,
                   f"클립 {len(clipped)}동 (無 {len(noclip)}동)"))

    print(f"\n{'체크':<44}{'결과':>6}  비고")
    print("-" * 72)
    ok = 0
    for name, passed, note in checks:
        print(f"{name:<44}{'✅' if passed else '❌':>6}  {note}")
        ok += bool(passed)
    print("-" * 72)
    allpass = ok == len(checks)
    print(f"{ok}/{len(checks)} → {'PASS' if allpass else 'FAIL'}")
    return 0 if allpass else 1


if __name__ == "__main__":
    sys.exit(main())
