"""평평 압출 슬래브 3D 수용 테스트 — flat_slabs end-to-end (계림동 실데이터).

Options(flat_slabs=True) → 지형 삼각메쉬 대신 평평 바닥 quad + 클래스 슬래브(도로·인도·녹지·하천).
실무자 'line→폴리곤→압출' 워크플로 자동화 검증: 삼각 지그재그 없음·인도 연석·클린 경계.

VWORLD_KEY(환경변수) + terrarium DEM(무키, 네트워크). CI 분리 로컬 게이트.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import trimesh

from terrain_engine import Options, convert
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
from terrain_engine.sources.vworld_cadastre import fetch_vworld_cadastre
from terrain_engine.sources.vworld_landcover import (derive_landcover_from_cadastre,
                                                     fetch_vworld_landcover)
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)   # 계림동 금호타운


def main():
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 환경변수 필요 — VWorld fetch에 사용")
        return 2

    bld = fetch_vworld_buildings(BBOX, key)
    cad = fetch_vworld_cadastre(BBOX, key)
    lc = fetch_vworld_landcover(BBOX, key) + fetch_vworld_road_surface(BBOX, key)
    der = derive_landcover_from_cadastre(cad)
    sw = fetch_vworld_sidewalk(BBOX, key)

    out = "poc/out_slabs"
    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(BBOX, f"{out}/dem.tif")
    opt = Options(out_dir=out, grid=200, formats=("obj",), flat_slabs=True)
    r = convert(dem, BBOX, opt, buildings=bld, cadastre=cad, landcover=lc + der + sw)

    sc = trimesh.load(r.files["obj"])
    names = set(sc.geometry) if isinstance(sc, trimesh.Scene) else set()

    def zmin(name):
        g = sc.geometry.get(name)
        return float(g.vertices[:, 2].min()) if g is not None else None

    road_z, side_z = zmin("ROAD"), zmin("SIDEWALK")

    checks = []
    checks.append(("슬래브 생성(도로·인도·녹지)", r.n_pavement_polys > 0))
    checks.append(("obj에 ROAD·SIDEWALK 슬래브", {"ROAD", "SIDEWALK"} <= names))
    checks.append(("녹지 슬래브(GREEN)", "GREEN" in names))
    checks.append(("평평 바닥 quad(삼각메쉬 아님)", r.n_points <= 8))
    checks.append(("인도가 도로보다 위(연석)",
                   road_z is not None and side_z is not None and side_z > road_z + 0.1))
    checks.append(("건물 동반", any(n.startswith("BUILDING") for n in names)))

    print("=" * 62)
    print(f"평평 슬래브 3D — 계림동 (슬래브 {r.n_pavement_polys} · 건물 {r.n_buildings} · "
          f"바닥정점 {r.n_points})")
    print(f"  클래스 지오메트리: {sorted(names)}")
    if road_z is not None and side_z is not None:
        print(f"  도로 z_min={road_z:.3f}  인도 z_min={side_z:.3f}  연석차={side_z-road_z:.3f}m")
    print("=" * 62)
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    passed = all(ok for _, ok in checks)
    print("=" * 62)
    print("전체 통과 ✅" if passed else "실패 — 조사 필요 ❌")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
