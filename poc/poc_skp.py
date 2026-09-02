"""skp 내보내기 PoC — 채색 obj Scene(poc/out_city)을 .skp로 변환·측정·재검증.

스펙 docs/superpowers/specs/2026-09-02-skp-export-design.md §5 PoC.
입력: poc/verify_city.py가 생성한 poc/out_city/terrain.obj (채색 Scene+MTL).

퇴화 면 방어: openskp는 엄격한 평면성 검증(span×1e-6)을 하는데, 면적≈0
슬리버 삼각형은 Newell 법선 정규화의 부동소수점 노이즈로 비평면 오판되어
SkpWriteError가 난다 — 기하 기여가 없는 면이므로 스킵이 무손실(스킵 수 리포트).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import trimesh
from openskp import SkpWriteError, create, open_existing

OBJ = "poc/out_city/terrain.obj"
OUT = "poc/out_city/terrain.skp"
# Task 1 실증 확정: SketchUp 내부 단위는 인치(README "Z-up, inches" +
# scene.py의 INCHES_TO_MM/INCHES_TO_M=25.4/0.0254 변환 상수로 교차 확인).
# 미터 좌표는 저장 전 이 값을 곱한다.
SCALE = 39.3701


def main():
    if not os.path.exists(OBJ):
        print(f"{OBJ} 없음 — 먼저 poc/verify_city.py 실행")
        return 2
    sc = trimesh.load(OBJ)
    n_geoms = len(sc.geometry)
    total_faces = sum(len(g.faces) for g in sc.geometry.values())

    t0 = time.time()
    builder = create()
    # OpenSKP 제약(Task 1 실증): add_material은 모든 add_face 호출보다 먼저,
    # add_component_definition(면 포함)은 모든 add_instance 호출보다 먼저
    # 끝나 있어야 한다 — 클래스 루프 안에서 재질+정의+인스턴스를 함께 호출하면
    # 두 번째 클래스부터 SkpWriteError("add_material must be called before
    # any add_face calls" 등)가 난다. 재질 전체 → 정의 전체 → 인스턴스 전체
    # 3단계로 분리한다.
    mats = {}
    for name, g in sc.geometry.items():
        mat = getattr(g.visual, "material", None)
        rgb = (tuple(int(c) for c in mat.diffuse[:3]) if mat is not None
               else (200, 200, 200))
        mats[name] = builder.add_material(name, rgb)

    comps = {}
    skipped = {}  # {지오메트리명: SkpWriteError 스킵 면 수} — 리포트용
    for name, g in sc.geometry.items():
        v = g.vertices * SCALE
        n_skip = 0
        with builder.add_component_definition(name) as comp:
            for tri in g.faces:
                try:
                    comp.add_face([tuple(v[i]) for i in tri],
                                  material=mats[name])
                except SkpWriteError:
                    # 퇴화(슬리버) 삼각형 — 라이브러리 판정 그대로 스킵
                    n_skip += 1
        if n_skip:
            skipped[name] = n_skip
        comps[name] = comp

    for name in sc.geometry:
        builder.add_instance(comps[name], translation=(0, 0, 0))

    builder.save(OUT)
    dt = time.time() - t0
    size_mb = os.path.getsize(OUT) / 1e6

    # 재로드 교차검증 — 예외 없는 파싱이 1차 관문
    # (참고: open_existing()은 Tuple[SkpBuilder, warnings, defs]를 반환하는
    # 쓰기-재개용 API다. 여기서는 단순 예외 발생 여부만 보므로 그대로 둔다.)
    re_ok = True
    try:
        open_existing(OUT)
    except Exception as e:  # noqa: BLE001 — PoC 리포트용
        re_ok = False
        print("재로드 실패:", e)

    print("=" * 60)
    print(f"입력: {n_geoms}지오메트리 · {total_faces:,}삼각형")
    print(f"쓰기: {dt:.1f}s · {size_mb:.1f}MB · 재로드 {'OK' if re_ok else 'FAIL'}")
    n_skip_total = sum(skipped.values())
    if n_skip_total:
        detail = " · ".join(f"{k} {n}면" for k, n in skipped.items())
        pct = n_skip_total / total_faces * 100
        print(f"스킵: {detail} (퇴화 삼각형, 전체 {pct:.3f}%)")
        if pct > 0.1:
            print("경고: 스킵 비율이 0.1%를 초과 — 게이트 판단 자료로 보고 필요")
    print("=" * 60)
    return 0 if re_ok else 1


if __name__ == "__main__":
    sys.exit(main())
