"""도로 선형(차선 마킹+도로중심선) 라이브 회귀 — 다지역 end-to-end.
게이트: 중심선 리본≥1·실패 0 · obj ROAD_CENTERLINE 실재 · siteplan 단일선 · 마킹 실재.
실행: VWORLD_KEY=... .venv/bin/python poc/verify_road_lines.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ezdxf

from terrain_engine import Options, convert
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
from terrain_engine.sources.vworld_landcover import fetch_vworld_landcover
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk
from terrain_engine.sources.vworld_road import fetch_vworld_road

REGIONS = [
    ("계림동", (126.9155, 35.1589, 126.9265, 35.1679), False),
    ("강남역", (127.025, 37.495, 127.036, 37.504), False),
    ("남산(산지)", (126.982, 37.547, 126.994, 37.555), True),   # auto→draped
]


def _obj_has(path, name):
    with open(path) as f:
        return any(ln.strip() == f"o {name}" for ln in f)


def run(idx, name, bbox, auto):
    key = os.environ["VWORLD_KEY"]
    out = f"poc/out_rl_{idx}"                 # 안정 인덱스(해시는 PYTHONHASHSEED로 매 실행 변동)
    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(bbox, f"{out}/dem.tif")
    bld = fetch_vworld_buildings(bbox, key)
    lc = (fetch_vworld_landcover(bbox, key) + fetch_vworld_road_surface(bbox, key)
          + fetch_vworld_sidewalk(bbox, key))
    roads = fetch_vworld_road(bbox, key)
    opt = (Options(out_dir=out, grid=200, formats=("obj", "siteplan_dxf"), auto_terrain=True)
           if auto else
           Options(out_dir=out, grid=200, formats=("obj", "siteplan_dxf"), flat_slabs=True))
    r = convert(dem, bbox, opt, buildings=bld, landcover=lc, roads=roads)
    cl_fail = sum(1 for w in r.warnings if "도로중심선 처리 실패" in w)
    doc = ezdxf.readfile(r.files["siteplan_dxf"])
    n_site_cl = sum(1 for e in doc.modelspace() if e.dxf.layer == "ROAD_CENTERLINE")
    checks = [
        ("중심선 리본 ≥1", r.n_road_centerlines >= 1, f"{r.n_road_centerlines}개"),
        ("중심선 드레이프 실패 0", cl_fail == 0, f"실패 {cl_fail}"),
        ("obj ROAD_CENTERLINE 실재", _obj_has(r.files["obj"], "ROAD_CENTERLINE"), "3D"),
        ("siteplan 단일선 ≥1", n_site_cl >= 1, f"{n_site_cl}선"),
        ("마킹 생성 ≥1", r.n_marking_polys >= 1, f"{r.n_marking_polys}개"),
    ]
    ok = sum(p for _, p, _ in checks)
    print(f"\n[{name}] mode={r.terrain_mode} 도로세그 {len(roads)} 마킹 {r.n_marking_polys}")
    for n, p, note in checks:
        print(f"  [{'PASS' if p else 'FAIL'}] {n:<24} {note}")
    return ok == len(checks)


def main():
    if not os.environ.get("VWORLD_KEY"):
        print("VWORLD_KEY 필요"); return 2
    allok = all(run(i, n, b, a) for i, (n, b, a) in enumerate(REGIONS))
    print("\n" + ("전체 통과 ✅" if allok else "실패 — 조사 필요 ❌"))
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
