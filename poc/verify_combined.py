"""#1 결합 수용 테스트 — 도로 landcover + 인도 sidewalk를 한 convert로.

지금까지 라이브 verify는 marking / sidewalk를 따로 돌린 것뿐. #1(인도-도로 priority
상호클리핑 + 연석 리프트, c3718ef)은 TDD 합성 테스트로만 통과했고 실데이터로 도로+인도를
동시에 넣었을 때의 carve/연석은 미검증이었다. 이 스크립트가 그 갭을 메운다.

핵심 검증(c3718ef가 남긴 '한계 — 실데이터 검증 대기'):
  - carve      : sidewalk(priority -1)가 road(priority 0)를 difference로 파냄
  - road 손실   : difference가 분리형 MultiPolygon이면 conform_ring_to_terrain이
                  최대 파트만 남겨 도로조각이 손실될 수 있음 → 파낸 양이 인도 면적을
                  크게 넘지 않아야 함(초과분 = 손실).
  - 연석 리프트  : 인도 표면이 인접 도로 표면보다 CURB_LIFT_M(+0.15m)만큼 위.

소스 = VWorld WFS 전량:
  fetch_vworld_landcover(bbox, key) → road/parking/green(피복)
  fetch_vworld_sidewalk(bbox, key)  → sidewalk(수치지형도 인도)
둘을 한 landcover 리스트로 합쳐 convert → drape_pavement가 상호클리핑.

VWORLD_KEY(환경변수) + terrarium DEM(무키, 네트워크) 필요 → CI와 분리된 로컬 게이트.
대상지 = 계림동 금호타운(데모 기본). 실무자 '도로 안에 인도 포함' 케이스를 실측.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import trimesh

from terrain_engine import Options, convert
from terrain_engine.pavement import CURB_LIFT_M
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_landcover import fetch_vworld_landcover
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)  # 계림동 금호타운 (~1km)


def _draped_mesh(obj_path, name):
    """OBJ Scene에서 클래스 지오메트리(ROAD/SIDEWALK…) 반환 — 없으면 None."""
    sc = trimesh.load(obj_path)
    if not isinstance(sc, trimesh.Scene):
        return None
    return sc.geometry.get(name)


def _median_curb_dz(sidewalk_mesh, road_mesh, sample=500):
    """인도 정점 각각에서 가장 가까운 도로 정점과의 z차(연석) 중앙값.

    carve 후 인도-도로는 XY상 인접(겹치지 않음)하므로 최근접점끼리는 지형이
    거의 같다 → dz ≈ CURB_LIFT_M. 지형 경사 노이즈는 최근접으로 억제된다.
    """
    sv = sidewalk_mesh.vertices
    rv = road_mesh.vertices
    if len(sv) == 0 or len(rv) == 0:
        return None
    if len(sv) > sample:
        idx = np.linspace(0, len(sv) - 1, sample).astype(int)
        sv = sv[idx]
    dz = []
    for x, y, z in sv:
        d2 = (rv[:, 0] - x) ** 2 + (rv[:, 1] - y) ** 2
        j = int(np.argmin(d2))
        dz.append(z - rv[j, 2])
    return float(np.median(dz))


def main():
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 환경변수 필요 — VWorld WFS landcover/sidewalk fetch에 사용")
        return 2

    landcover = fetch_vworld_landcover(BBOX, key) + fetch_vworld_road_surface(BBOX, key)   # 주차/녹지 + 실측도로면
    sidewalk = fetch_vworld_sidewalk(BBOX, key)     # sidewalk
    road_rings = sum(len(it["rings"]) for it in landcover if it.get("class") == "road")
    sw_rings = sum(len(it["rings"]) for it in sidewalk)

    out = "poc/out_combined"
    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(BBOX, f"{out}/dem.tif")
    opt = Options(out_dir=out, grid=200, formats=("obj", "mesh_dxf"))

    # baseline = 피복만(인도 제외) → ROAD 미클리핑. combined = 피복 + 인도.
    base_out = f"{out}/base"
    os.makedirs(base_out, exist_ok=True)
    opt_base = Options(out_dir=base_out, grid=200, formats=("obj",))
    r_base = convert(dem, BBOX, opt_base, landcover=landcover)
    r_comb = convert(dem, BBOX, opt, landcover=landcover + sidewalk)

    road_base = _draped_mesh(r_base.files["obj"], "ROAD")
    road_comb = _draped_mesh(r_comb.files["obj"], "ROAD")
    sw_comb = _draped_mesh(r_comb.files["obj"], "SIDEWALK")

    base_area = road_base.area if road_base is not None else 0.0
    comb_area = road_comb.area if road_comb is not None else 0.0
    sw_area = sw_comb.area if sw_comb is not None else 0.0
    carved = base_area - comb_area              # 인도가 도로에서 파낸 면적(3D 근사)
    overlap = carved > 1.0                      # 1m² 이상 파였으면 겹침 있었다고 판단

    curb_dz = None
    if overlap and sw_comb is not None and road_comb is not None:
        curb_dz = _median_curb_dz(sw_comb, road_comb)

    checks = []
    checks.append(("VWorld 피복 도로 폴리곤 로드", road_rings > 0))
    checks.append(("VWorld 수치지형도 인도 로드", sw_rings > 0))
    checks.append(("combined obj에 ROAD + SIDEWALK 동반", road_comb is not None and sw_comb is not None))
    # carve: 겹침이 있으면 도로가 파여야 한다(combined < baseline).
    checks.append(("carve — 인도가 도로 면적 파냄(combined<baseline)", carved > 1.0))
    # 손실 가드: 파낸 양이 인도 면적을 크게 넘지 않음(초과 = MultiPolygon 도로조각 손실).
    checks.append(("도로조각 손실 없음 — 파낸양 ≤ 인도면적×1.2",
                   overlap and sw_area > 0 and carved <= sw_area * 1.2))
    # 연석: 인도가 도로보다 위(대략 +CURB_LIFT_M). 지형 노이즈 감안 [0.5×, 4×] 밴드.
    checks.append(("연석 리프트 — 인도가 도로 위 ≈ +%.2fm" % CURB_LIFT_M,
                   curb_dz is not None
                   and CURB_LIFT_M * 0.5 <= curb_dz <= CURB_LIFT_M * 4.0))
    checks.append(("파일 생성(obj + mesh_dxf)", set(r_comb.files) == {"obj", "mesh_dxf"}))

    print("=" * 66)
    print(f"#1 결합 수용 — 계림동 (도로 {road_rings}링 · 보도 {sw_rings}링)")
    print("-" * 66)
    print(f"  ROAD 면적  baseline={base_area:8.1f}  combined={comb_area:8.1f}")
    print(f"  파낸 면적(carve)={carved:8.1f}   SIDEWALK 면적={sw_area:8.1f}")
    print(f"  연석 dz(중앙값)={('%.3fm' % curb_dz) if curb_dz is not None else 'N/A(겹침 없음)'}")
    print("=" * 66)
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    passed = all(ok for _, ok in checks)
    print("=" * 66)
    print("전체 통과 ✅" if passed else "실패 — 조사 필요 ❌")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
