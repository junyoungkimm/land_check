"""실무자 딜리버러블 재생성 — 계림동 flat_slabs 엔드투엔드 (영속 스크립트).

구 poc/out_gyerim_v3는 前버전(인도 버그수정 58cf81d·flat_slabs·colorplan 미반영)이라
스크래치패드 임시 스크립트로만 만들어져 재현 불가였음 → 이 스크립트로 영속화.

최신 반영본:
  - 수치지형도 인도 닫힌링=면 직접(58cf81d, 부풀림 오차 제거)
  - flat_slabs: 클린 2D 클래스 폴리곤 평평 압출(도로0·인도+0.14연석·건물층수),
    Z=0 정합(f2e4aa3, 40m 뜸 버그 해소). 녹지·하천 삼각 지그재그 원천 제거.
  - 2D 도면: colorplan_dxf(클린 색면, mesh_dxf 56MB 대체) + siteplan_dxf(라인+지번).

산출: obj·fbx·skp(3D) + siteplan_dxf·colorplan_dxf(2D) + LAYERS.txt.
VWORLD_KEY(환경변수) + terrarium DEM(무키, 네트워크). fbx는 Blender, skp는 openskp 필요.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from terrain_engine import Options, convert
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
from terrain_engine.sources.vworld_cadastre import fetch_vworld_cadastre
from terrain_engine.sources.vworld_landcover import (derive_landcover_from_cadastre,
                                                     fetch_vworld_landcover)
from terrain_engine.sources.vworld_road import fetch_vworld_road
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)   # 계림동 금호타운 (약 1km)
OUT = "poc/out_gyerim_v4"

LAYERS_TXT = """{site} — land_check 딜리버러블 레이어/클래스 안내
============================================================
대상지: {site}
좌표: EPSG belt 미터 (실좌표). flat_slabs 모드 — 대지 평평(z=0)·건물만 높이.
색상은 자리표시 — 실무자가 클래스별 map 적용.

[3D 모델] terrain.obj / terrain.fbx / terrain.skp / terrain.3ds
  평평 압출 슬래브(클린 2D 폴리곤을 각자 높이로 압출 — '삼각 지그재그' 없음).
  (3ds: 클래스별 명명 오브젝트 분리 — 3ds Max에서 map 적용. 색은 자리표시.)
  ROAD           도로 (바닥 z=0 기준)
  SIDEWALK       인도 (도로보다 +140mm 연석 — carve로 겹침 제거)
  PARKING        주차장
  MARKING_WHITE/YELLOW  차선 마킹(흰 차로선·노란 중앙선) — 4차로+ 도로
  ROAD_CENTERLINE       도로중심선(모든 도로, 얇은 리본 — 2D는 단일선)
  GREEN          녹지 (산/논밭)  ※3D도 클린 슬래브
  WATER          하천           ※3D도 클린 슬래브
  TERRAIN        평평 바닥판 (그 외 지형)
  BUILDING       건물 (LOD1 풋프린트 압출, 실측 층수)

[2D CAD 평면도]
  terrain_colorplan.dxf  클래스별 SOLID HATCH 색면 (클린·삼각형 없음, mesh_dxf 대체)
  terrain_siteplan.dxf   라인 워크플로용 클린 벡터 경계 + CADASTRE 지번
    ROAD / SIDEWALK   도로·인도 외곽선
    ROAD_CENTERLINE   도로중심선 단일선(라인 워크용 — 리본 외곽 아님)
    GREEN / WATER     녹지·하천 클린 폴리곤
    BUILDING          건물 풋프린트
    CADASTRE          지적 경계 + CADASTRE_LABEL(지번)
    (등고선은 평탄화로 off — 필요시 요청)

핵심 4클래스(실무자 우선): 도로 · 인도 · 녹지 · 하천
연석: 도로 0 기준 인도 +140mm (겹치지 않게 분리 = carve)
"""


def main():
    import argparse
    ap = argparse.ArgumentParser(description="land_check 실무자 딜리버러블 생성 (다지역)")
    ap.add_argument("--bbox", help="lon_min,lat_min,lon_max,lat_max (기본=계림동)")
    ap.add_argument("--out", default=OUT, help=f"출력 디렉토리 (기본 {OUT})")
    ap.add_argument("--name", default="광주 계림동 금호타운 일대 (약 1km)",
                    help="대상지 이름(LAYERS.txt 표기)")
    args = ap.parse_args()
    bbox = tuple(float(x) for x in args.bbox.split(",")) if args.bbox else BBOX
    out, name = args.out, args.name

    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 환경변수 필요 — VWorld fetch에 사용")
        return 2

    print(f"[{name}] 소스 fetch 중… bbox={bbox}")
    bld = fetch_vworld_buildings(bbox, key)
    cad = fetch_vworld_cadastre(bbox, key)
    lc = fetch_vworld_landcover(bbox, key)
    der = derive_landcover_from_cadastre(cad)
    sw = fetch_vworld_sidewalk(bbox, key)
    roads = fetch_vworld_road(bbox, key)
    rs = fetch_vworld_road_surface(bbox, key)
    print(f"  건물 {len(bld)} · 지적 {len(cad)} · 피복묶음 {len(lc)}+{len(der)} · "
          f"실측도로면 {len(rs)} · 인도묶음 {len(sw)} · 도로중심선 {len(roads)}")

    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(bbox, f"{out}/dem.tif")

    fmts = ("obj", "fbx", "skp", "3ds", "siteplan_dxf", "colorplan_dxf")
    opt = Options(out_dir=out, grid=200, formats=fmts, flat_slabs=True)
    print(f"convert(flat_slabs=True) formats={fmts} …")
    r = convert(dem, bbox, opt, buildings=bld, cadastre=cad,
                landcover=lc + rs + der + sw, roads=roads)

    with open(f"{out}/LAYERS.txt", "w") as f:
        f.write(LAYERS_TXT.format(site=name))

    print("=" * 62)
    print(f"딜리버러블 생성 완료 → {out}/")
    print(f"  슬래브 {r.n_pavement_polys} · 건물 {r.n_buildings} · 지적 {r.n_parcels} · "
          f"바닥정점 {r.n_points}")
    print(f"  마킹 {r.n_marking_polys} · 중심선 {r.n_road_centerlines}")
    for fmt in fmts:
        p = r.files.get(fmt)
        if p and os.path.exists(p):
            print(f"  [{fmt:14s}] {p}  ({os.path.getsize(p)/1e6:.2f} MB)")
        else:
            print(f"  [{fmt:14s}] 생성 안 됨 ⚠️")
    print(f"  [LAYERS.txt    ] {out}/LAYERS.txt")
    if r.warnings:
        print(f"  경고 {len(r.warnings)}건 (상위 3):")
        for w in r.warnings[:3]:
            print(f"    - {w}")
    print("=" * 62)
    return 0


if __name__ == "__main__":
    sys.exit(main())
