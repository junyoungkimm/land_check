"""차선 마킹 수용 테스트 — NGII 도로중심선 end-to-end(계림동).

N3L_A0020000 도로중심선 → load_ngii_road → convert(roads=) → 드레이프 마킹 오버레이.
원본 SHP는 다운로드 전용(dev 드롭). DEM=terrarium(무키, 네트워크). CI와 분리된 로컬 게이트.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import trimesh

from terrain_engine import Options, convert
from terrain_engine.sources.ngii_road import load_ngii_road
from terrain_engine.sources.terrarium import fetch_terrarium

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)   # 계림동 금호타운 ~1km
SHP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "data", "ngii", "_extract", "N3L_A0020000.shp")


def main():
    if not os.path.exists(SHP):
        print(f"NGII 도로중심선 SHP 필요 — {SHP}")
        return 2
    roads = load_ngii_road(SHP)
    multilane = [r for r in roads if r["lanes"] >= 4]
    out = "poc/out_marking"
    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(BBOX, f"{out}/dem.tif")
    opt = Options(out_dir=out, grid=200, formats=("obj", "mesh_dxf"))
    r = convert(dem, BBOX, opt, roads=roads)

    sc = trimesh.load(r.files["obj"])
    names = set(sc.geometry) if isinstance(sc, trimesh.Scene) else set()
    import ezdxf
    layers = {ly.dxf.name for ly in ezdxf.readfile(r.files["mesh_dxf"]).layers}

    checks = [
        ("도로중심선 로드", len(roads) > 0),
        ("4차로 이상 간선 존재", len(multilane) > 0),
        ("마킹 리본 생성", r.n_marking_polys > 0),
        ("obj MARKING_* 지오메트리", any(n.startswith("MARKING_") for n in names)),
        ("노란 중앙선 존재", "MARKING_YELLOW" in names),
        ("mesh_dxf MARKING 레이어", any(l.startswith("MARKING_") for l in layers)),
    ]
    print("=" * 60)
    print(f"마킹 수용 — 계림동 (도로 {len(roads)}세그 · 4차로+ {len(multilane)} · "
          f"마킹리본 {r.n_marking_polys})")
    print("=" * 60)
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    passed = all(ok for _, ok in checks)
    print("=" * 60)
    print("전체 통과 ✅" if passed else "실패 — 조사 필요 ❌")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
