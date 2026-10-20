"""라이브 검증 — 실측 도로경계면(lt_c_n3a0010000) 교체. VWORLD_KEY 필요.

체크: ①전국 커버(도심/산간/섬) ②양쪽 모드 convert clean + 도로 포장 존재
     ③대형 bbox 재귀타일링 중복 없음(>1000 폴리곤).
"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from terrain_engine import Options, convert
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
from terrain_engine.sources.vworld_cadastre import fetch_vworld_cadastre
from terrain_engine.sources.vworld_landcover import (fetch_vworld_landcover,
                                                     derive_landcover_from_cadastre)
from terrain_engine.sources.vworld_road import fetch_vworld_road
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface
from terrain_engine.sources._vworld import wfs_features

KEY = os.environ["VWORLD_KEY"]
REGIONS = {
    "계림동(도심)":  (126.9155, 35.1589, 126.9265, 35.1679),
    "화개면(산간)":  (127.620, 35.230, 127.645, 35.252),
    "울릉도(섬)":    (130.900, 37.480, 130.912, 37.492),
}
checks = []

def check(name, ok, detail=""):
    checks.append(ok)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name} {detail}")

# ① 전국 커버
print("① 전국 커버(실측 도로면 존재)")
for name, bbox in REGIONS.items():
    rs = fetch_vworld_road_surface(bbox, KEY)
    n = sum(len(it["rings"]) for it in rs)
    check(f"{name} 도로면", n > 0, f"({n} rings)")

# ② 양쪽 모드 convert clean + 도로 포장 존재
print("② 양쪽 모드 convert clean + 도로 포장")
bbox = REGIONS["계림동(도심)"]
bld = fetch_vworld_buildings(bbox, KEY); cad = fetch_vworld_cadastre(bbox, KEY)
lc = fetch_vworld_landcover(bbox, KEY); der = derive_landcover_from_cadastre(cad)
sw = fetch_vworld_sidewalk(bbox, KEY); roads = fetch_vworld_road(bbox, KEY)
rs = fetch_vworld_road_surface(bbox, KEY)
dem = fetch_terrarium(bbox, tempfile.mktemp(suffix=".tif"))
for flat in (True, False):
    opt = Options(out_dir=tempfile.mkdtemp(), grid=200, formats=("obj",),
                  flat_slabs=flat, auto_terrain=False)
    r = convert(dem, bbox, opt, buildings=bld, cadastre=cad,
                landcover=lc + rs + der + sw, roads=roads)
    mode = "flat" if flat else "draped"
    check(f"{mode} convert 도로 포장 존재", r.n_pavement_polys > 0,
          f"(포장 {r.n_pavement_polys})")

# ③ 대형 bbox 재귀타일링 중복 없음
print("③ 대형 bbox(서울 ~4.5km) 타일링 dedup")
BIG = (126.970, 37.550, 127.020, 37.590)
feats = wfs_features(BIG, KEY, "lt_c_n3a0010000", max_depth=5)
ids = [f.get("id") for f in feats]
check("타일링 완전수집 >1000", len(feats) > 1000, f"({len(feats)}건)")
check("id 중복 없음", len(set(ids)) == len(feats), f"(고유 {len(set(ids))}/{len(feats)})")

print(f"\n결과: {sum(checks)}/{len(checks)} PASS")
sys.exit(0 if all(checks) else 1)
