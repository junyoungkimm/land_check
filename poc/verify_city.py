"""도심 결합 수용 테스트 — 실지역에서 지형+건물+지적+피복 전체 파이프라인.

VWorld 국가건물(LT_C_SPBD) + 지적(LP_PA_CBND_BUBUN) + 피복(UPISUQ 주차·녹지 + 실측 도로경계면 + 지목 파생)
+ terrarium 지형 → convert → 채색 매싱 모델 검증. API키: 환경변수 VWORLD_KEY.
네트워크 필요(CI와 분리). bbox는 poc_landcover.py 검증 영역(북촌+삼청공원 ~1km).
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
from terrain_engine.sources.vworld_landcover import (
    derive_landcover_from_cadastre, fetch_vworld_landcover)
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface

BBOX = (126.9790, 37.5770, 126.9900, 37.5860)  # 북촌+삼청공원 (~1km)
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
    landcover = (fetch_vworld_landcover(BBOX, KEY)
                 + fetch_vworld_road_surface(BBOX, KEY)
                 + derive_landcover_from_cadastre(cadastre))
    opt = Options(out_dir=out, grid=200,   # 도심 채색 권장 해상도(스펙 §1)
                  formats=("obj", "stl", "mesh_dxf", "contour_dxf",
                           "siteplan_dxf", "fbx", "skp"))
    r = convert(dem, BBOX, opt, buildings=buildings, cadastre=cadastre,
                landcover=landcover)

    checks = []
    checks.append(("건물 압출", r.n_buildings > 0))
    checks.append(("실측 층수 보유(국가건물)", r.n_buildings_assumed < r.n_buildings))
    checks.append(("지적 필지", r.n_parcels > 0))
    checks.append(("피복 폴리곤 수용", r.n_landcover_polys > 0))
    checks.append(("피복 분류 커버리지(자연계열) >3%", r.landcover_coverage > 3.0))
    checks.append(("7개 파일 생성",
                   set(r.files) == {"obj", "stl", "mesh_dxf", "contour_dxf",
                                    "siteplan_dxf", "fbx", "skp"}))
    sc = trimesh.load(r.files["obj"])
    names = set(sc.geometry) if isinstance(sc, trimesh.Scene) else set()
    checks.append(("obj Scene ≥4 지오메트리(스펙 §5)", len(names) >= 4))
    checks.append(("obj 도로 드레이프 + green 분류 존재",
                   ("ROAD" in names)
                   and any(n.startswith("TERRAIN_GREEN") for n in names)))
    checks.append(("포장면 드레이프 수용", r.n_pavement_polys > 0))
    doc = ezdxf.readfile(r.files["mesh_dxf"])
    layers = {ly.dxf.name for ly in doc.layers}
    checks.append(("mesh_dxf 레이어(도로 드레이프·지형·건물·지적)",
                   {"ROAD", "TERRAIN_GROUND", "BUILDING", "CADASTRE"} <= layers))
    sdoc = ezdxf.readfile(r.files["siteplan_dxf"])
    texts = [e for e in sdoc.modelspace() if e.dxftype() == "TEXT"]
    checks.append(("siteplan 지번 라벨", len(texts) > 0))
    from openskp import SkpFile
    smodel = SkpFile.open(r.files["skp"]).parse()   # 예외 시 스크립트 실패
    skp_names = {d.name for d in smodel.definitions.values()}
    checks.append(("skp 생성·재로드 + ROAD 컴포넌트",
                   os.path.getsize(r.files["skp"]) > 0 and "ROAD" in skp_names))
    # 1e6: 실측 fbx ~3MB — 빈/깨진 fbx(수 KB)를 배제하는 정직한 하한
    checks.append(("fbx 생성", os.path.getsize(r.files["fbx"]) > 1e6))

    tex_out = out + "_tex"
    os.makedirs(tex_out, exist_ok=True)
    topt = Options(out_dir=tex_out, grid=200, formats=("obj",), texture=True)
    tr = convert(dem, BBOX, topt, buildings=buildings, cadastre=cadastre,
                 landcover=landcover)
    import trimesh as _tm
    tsc = _tm.load(tr.files["obj"])
    tex_geoms = [g for n, g in tsc.geometry.items()
                 if n.startswith("TERRAIN_")
                 and getattr(g.visual, "uv", None) is not None]
    checks.append(("텍스처 obj UV·이미지", len(tex_geoms) >= 4))

    print("=" * 60)
    print(f"도심 수용 테스트 — 북촌 (건물 {r.n_buildings}동 · 지적 {r.n_parcels}필지 · "
          f"피복 {r.n_landcover_polys}폴리곤 · 포장면 {r.n_pavement_polys}폴리곤 · "
          f"커버리지 {r.landcover_coverage:.1f}%)")
    print("=" * 60)
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    passed = all(ok for _, ok in checks)
    print("=" * 60)
    print("전체 통과 ✅" if passed else "실패 — 조사 필요 ❌")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
