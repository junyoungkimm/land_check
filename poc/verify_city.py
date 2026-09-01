"""도심 결합 수용 테스트 — 실지역에서 지형+건물+지적 전체 파이프라인.

VWorld 국가건물(LT_C_SPBD) + VWorld 지적(무료 API키) + terrarium 지형 → convert
→ 결합 파일 검증. API키: 환경변수 VWORLD_KEY. 네트워크 필요(CI와 분리).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ezdxf
import trimesh

from terrain_engine import Options, convert
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
from terrain_engine.sources.vworld_cadastre import fetch_vworld_cadastre

BBOX = (126.9835, 37.5810, 126.9855, 37.5830)  # 북촌 소구역
KEY = os.environ.get("VWORLD_KEY")


def main():
    if not KEY:
        print("VWORLD_KEY 환경변수 필요 — 예: VWORLD_KEY=<키> python3 poc/verify_city.py")
        return 2
    out = "poc/out_city"
    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(BBOX, f"{out}/dem.tif")
    buildings = fetch_vworld_buildings(BBOX, KEY)
    cadastre = fetch_vworld_cadastre(BBOX, KEY)
    opt = Options(out_dir=out,
                  formats=("obj", "stl", "mesh_dxf", "contour_dxf", "siteplan_dxf"))
    r = convert(dem, BBOX, opt, buildings=buildings, cadastre=cadastre)

    checks = []
    checks.append(("건물 압출", r.n_buildings > 0))
    checks.append(("실측 층수 보유(국가건물)", r.n_buildings_assumed < r.n_buildings))
    checks.append(("지적 필지", r.n_parcels > 0))
    checks.append(("5개 파일 생성",
                   set(r.files) == {"obj", "stl", "mesh_dxf", "contour_dxf", "siteplan_dxf"}))
    checks.append(("obj 재로드", trimesh.load(r.files["obj"]) is not None))
    doc = ezdxf.readfile(r.files["mesh_dxf"])
    layers = {ly.dxf.name for ly in doc.layers}
    checks.append(("mesh_dxf 레이어", {"TERRAIN", "BUILDING", "CADASTRE"} <= layers))
    sdoc = ezdxf.readfile(r.files["siteplan_dxf"])
    texts = [e for e in sdoc.modelspace() if e.dxftype() == "TEXT"]
    checks.append(("siteplan 지번 라벨", len(texts) > 0))

    print("=" * 60)
    print(f"도심 수용 테스트 — 북촌 (건물 {r.n_buildings}동 · 지적 {r.n_parcels}필지 · "
          f"높이추측 {r.n_buildings_assumed})")
    print("=" * 60)
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    passed = all(ok for _, ok in checks)
    print("=" * 60)
    print("전체 통과 ✅" if passed else "실패 — 조사 필요 ❌")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
