"""보도(인도) 수용 테스트 — VWorld WFS 수치지형도 인도 end-to-end.

VWorld WFS lt_l_n3a0033320(수치지형도 인도, 선형) → fetch_vworld_sidewalk(bbox, key) →
폭 buffer로 도로변 얇은 띠 폴리곤 → convert → 지형 위 크리스프 드레이프 면(도로와 동형).
실무자가 쓰는 데이터(도로변 조밀). 구 보도구간(lt_c_a4subsidiarysection)에서 교체(2026-09-29).

VWORLD_KEY(환경변수) + terrarium DEM(무키, 네트워크) 필요 → CI와 분리된 로컬 게이트.
대상지 = 계림동 금호타운(데모 기본). WFS는 bbox 질의라 박스 전역 보도가 유입된다.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ezdxf
import numpy as np
import trimesh

from terrain_engine import Options, convert
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)  # 계림동 금호타운 (~1km)


def main():
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 환경변수 필요 — VWorld WFS 수치지형도 인도 fetch에 사용")
        return 2

    sidewalk = fetch_vworld_sidewalk(BBOX, key)  # 표준 landcover(EPSG:4326)
    n_rings = sum(len(it["rings"]) for it in sidewalk)

    out = "poc/out_sidewalk"
    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(BBOX, f"{out}/dem.tif")
    opt = Options(out_dir=out, grid=200,
                  formats=("obj", "stl", "mesh_dxf"))
    r = convert(dem, BBOX, opt, landcover=sidewalk)

    sc = trimesh.load(r.files["obj"])
    names = set(sc.geometry) if isinstance(sc, trimesh.Scene) else set()
    doc = ezdxf.readfile(r.files["mesh_dxf"])
    layers = {ly.dxf.name for ly in doc.layers}

    # SIDEWALK 지오메트리가 지형 z 범위 안에 앉았는지 — 드레이프 크리스프 확인.
    # convert가 DEM 밖 폴리곤을 클립하므로(리뷰 #8), 남은 면은 전부 지형 z 근처.
    # 지형은 피복 유무에 따라 TERRAIN / TERRAIN_GROUND / TERRAIN_* 로 나뉘므로
    # 비-SIDEWALK 전체(지형·건물)에서 밴드를 잡는다.
    sidewalk_geom = sc.geometry.get("SIDEWALK") if isinstance(sc, trimesh.Scene) else None
    within_band = False
    if isinstance(sc, trimesh.Scene) and sidewalk_geom is not None:
        base_z = np.concatenate([g.vertices[:, 2] for n, g in sc.geometry.items()
                                 if n != "SIDEWALK"])
        sz = sidewalk_geom.vertices[:, 2]
        # 지형 범위 안(offset 수십 cm 여유) — DEM 밖 외삽 폭주 배제
        within_band = bool((sz.min() >= base_z.min() - 1.0)
                           and (sz.max() <= base_z.max() + 1.0))

    checks = []
    checks.append(("VWorld WFS 수치지형도 인도 → 표준 sidewalk 링 로드", n_rings > 0))
    checks.append(("계림동 박스 내 보도 드레이프 수용(클립 후)", r.n_pavement_polys > 0))
    checks.append(("obj Scene에 SIDEWALK 지오메트리", "SIDEWALK" in names))
    checks.append(("obj에 지형 TERRAIN 동반", any(n.startswith("TERRAIN") for n in names)))
    checks.append(("mesh_dxf SIDEWALK 레이어", "SIDEWALK" in layers))
    checks.append(("SIDEWALK가 지형 z 밴드 내(크리스프 드레이프·폭주 없음)", within_band))
    checks.append(("3개 파일 생성", set(r.files) == {"obj", "stl", "mesh_dxf"}))

    print("=" * 60)
    print(f"보도 수용 테스트 — 계림동 (박스 내 보도 {n_rings}링 · "
          f"드레이프 {r.n_pavement_polys}폴리곤)")
    print("=" * 60)
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    passed = all(ok for _, ok in checks)
    print("=" * 60)
    print("전체 통과 ✅" if passed else "실패 — 조사 필요 ❌")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
