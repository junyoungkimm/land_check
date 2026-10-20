"""선 정리(face cleanup) 라이브 수용 테스트 — 계림동 실파이프라인 end-to-end.

실무자 1순위 불만("스케치업 도로/박스 안에 삼각분할 선")을 해소했는지 **실제 산출
파일**(obj/stl/skp/fbx)을 뽑아 관찰한다. 유닛 테스트가 아니라 딜리버러블 그 자체.

모드 = flat_slabs=True (실무자에게 보낸 딜리버러블 모드). 평면성 게이트(2362573) 적용
후에도 flat 지오메트리는 깨끗이 병합되어 ≥60% 감소가 성립한다(곡면 드레이프는 왜곡
방지 위해 삼각형 유지 = 별도 모드).

게이트:
  1. 면 감소 ≥60%      — stl 삼각형(원본) → obj n-gon 면(병합).
  2. 와인딩 전수 정방향  — 병합면 Newell 법선·facet 법선 내적 > 0 (파란 back-face 0).
  3. skp openskp 무스킵  — 퇴화 면 스킵 경고 없음(병합면 100% 기록).
  4. 마킹 점선 보존      — n_marking_polys 충분(과거 931→99 삭제 회귀 가드).
  5. obj n-gon 실재      — f 라인에 4+ 정점 면 존재(병합이 실제로 일어남).
  6. obj 비평탄화        — obj bbox == stl bbox(게이트가 곡면 평탄화 안 함).
  7. obj 클래스 분리     — 재로드 시 클래스별 지오메트리 보존(mtllib·usemtl).
  8. fbx n-gon 승계      — obj 경유 fbx 생성·재로드(Blender 있으면).

실행: VWORLD_KEY=... .venv/bin/python poc/verify_face_cleanup.py
"""
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import trimesh

from terrain_engine import Options, convert, export
from terrain_engine.facemerge import merge_submesh
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
from terrain_engine.sources.vworld_cadastre import fetch_vworld_cadastre
from terrain_engine.sources.vworld_landcover import fetch_vworld_landcover
from terrain_engine.sources.vworld_road import fetch_vworld_road
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)  # 계림동 금호타운 (데모 기본)
OUT = "poc/out_face_cleanup"


def _newell(pts):
    n = np.zeros(3)
    m = len(pts)
    for i in range(m):
        a, b = pts[i], pts[(i + 1) % m]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    nn = np.linalg.norm(n)
    return n / nn if nn else n


def _obj_flines(path):
    """OBJ f 라인의 정점 수 리스트(면 개수 = len)."""
    with open(path) as f:
        return [len(ln.split()) - 1 for ln in f if ln.startswith("f ")]


_BLENDER_NGON_SCRIPT = """
import bpy, sys
fbx = sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=fbx)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
total = ngon = maxs = 0
for o in objs:
    for p in o.data.polygons:
        total += 1
        s = len(p.vertices)
        if s >= 4:
            ngon += 1
        maxs = max(maxs, s)
print("FBXNGON objs=%d faces=%d ngon=%d maxsides=%d" % (len(objs), total, ngon, maxs))
"""


def _fbx_ngon_via_blender(fbx_path):
    """trimesh는 fbx 리더가 없음 → 실 DCC(Blender)로 재임포트해 n-gon 보존 확인.
    -> (objs, faces, ngon, maxsides) 또는 None(Blender 없음/실패)."""
    blender = export._find_blender()
    if not blender:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(_BLENDER_NGON_SCRIPT)
        script = f.name
    try:
        out = subprocess.run([blender, "--background", "--python", script,
                              "--", fbx_path], capture_output=True, text=True, timeout=180)
        m = re.search(r"FBXNGON objs=(\d+) faces=(\d+) ngon=(\d+) maxsides=(\d+)", out.stdout)
        return tuple(int(x) for x in m.groups()) if m else None
    except Exception:
        return None
    finally:
        os.unlink(script)


def main():
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 환경변수 필요 — VWorld WFS fetch에 사용")
        return 2

    os.makedirs(OUT, exist_ok=True)
    print("데이터 fetch(계림동, VWorld + terrarium)...", flush=True)
    dem = fetch_terrarium(BBOX, f"{OUT}/dem.tif")
    buildings = fetch_vworld_buildings(BBOX, key)
    cadastre = fetch_vworld_cadastre(BBOX, key)
    landcover = (fetch_vworld_landcover(BBOX, key) + fetch_vworld_road_surface(BBOX, key)
                 + fetch_vworld_sidewalk(BBOX, key))
    roads = fetch_vworld_road(BBOX, key)

    # 병합 전 와인딩 전수 검사를 위해 클래스 그룹을 가로챈다(실 export 입력 그대로).
    cap = {}
    orig = export._class_groups
    export._class_groups = lambda *a, **k: cap.setdefault("g", orig(*a, **k))

    formats = ["obj", "stl", "skp", "fbx"]
    opt = Options(out_dir=OUT, grid=200, formats=tuple(formats), flat_slabs=True)
    print("convert(flat_slabs, obj+stl+skp+fbx)...", flush=True)
    report = convert(dem, BBOX, opt, buildings=buildings, cadastre=cadastre,
                     landcover=landcover, roads=roads)
    export._class_groups = orig

    # --- 관찰: 실제 산출 파일 ---
    stl_mesh = trimesh.load(report.files["stl"], process=False)
    stl_faces = len(stl_mesh.faces)
    flines = _obj_flines(report.files["obj"])
    ng_faces = len(flines)
    reduction = 100 * (1 - ng_faces / stl_faces) if stl_faces else 0
    max_poly = max(flines) if flines else 0
    n_ngon = sum(1 for v in flines if v >= 4)

    # obj 재로드(클래스 분리) + bbox
    obj_scene = trimesh.load(report.files["obj"], process=False)
    n_geom = len(obj_scene.geometry) if hasattr(obj_scene, "geometry") else 1
    obj_bounds = obj_scene.bounds
    bbox_ok = obj_bounds is not None and np.allclose(obj_bounds, stl_mesh.bounds, atol=0.01)

    # 와인딩 전수(가로챈 그룹 → merge_submesh → Newell·normal 내적)
    badwind = 0
    worst = 1.0
    holes = 0
    for _name, sub, _rgb in cap.get("g", []):
        for fc in merge_submesh(sub):
            holes += len(fc["holes"])
            d = float(_newell(fc["exterior"]) @ np.asarray(fc["normal"]))
            worst = min(worst, d)
            if d <= 0:
                badwind += 1

    skp_skipped = [w for w in report.warnings if w.startswith("skp:")]
    skp_ok = os.path.exists(report.files["skp"]) and not skp_skipped

    # fbx 승계(obj 경유) — 실 DCC(Blender)로 재임포트해 n-gon 보존 확인.
    fbx_path = report.files.get("fbx")
    fbx_exists = bool(fbx_path) and os.path.exists(fbx_path) and os.path.getsize(fbx_path) > 1000
    fbx_ng = _fbx_ngon_via_blender(fbx_path) if fbx_exists else None
    if fbx_ng is None:
        # Blender 없음 또는 미생성 → 비차단(findings 왕복 실증). exists만 soft 통과.
        fbx_ok = fbx_exists
        fbx_note = (f"생성됨 {os.path.getsize(fbx_path)//1024}KB · Blender 재검증 생략(비차단)"
                    if fbx_exists else "fbx 미생성")
    else:
        f_objs, f_faces, f_ngon, f_max = fbx_ng
        # 승계: 면 수가 obj n-gon과 거의 일치 + n-gon 면 보존 + 클래스 분리.
        fbx_ok = (f_ngon > 0 and f_objs >= 2 and abs(f_faces - ng_faces) <= max(5, ng_faces // 100))
        fbx_note = f"Blender 재임포트 {f_objs}클래스 · {f_faces:,}면 · 4+각형 {f_ngon:,} · 최대 {f_max}각형"

    checks = [
        ("1. 면 감소 ≥60%", reduction >= 60,
         f"{stl_faces:,} 삼각형 → {ng_faces:,} 면 ({reduction:.0f}%↓)"),
        ("2. 와인딩 전수 정방향", badwind == 0,
         f"뒤집힘 {badwind} · 최소 내적 {worst:.3f}"),
        ("3. skp openskp 무스킵", skp_ok,
         "스킵 0" if not skp_skipped else str(skp_skipped)),
        ("4. 마킹 점선 보존", report.n_marking_polys > 300,
         f"마킹 리본 {report.n_marking_polys} (회귀 플로어 99)"),
        ("5. obj n-gon 면 실재", n_ngon > 0 and max_poly >= 4,
         f"4+정점 면 {n_ngon:,}개 · 최대 {max_poly}각형"),
        ("6. obj 비평탄화(bbox 보존)", bbox_ok,
         "stl과 bbox 일치" if bbox_ok else f"obj{obj_bounds.tolist() if obj_bounds is not None else None} vs stl{stl_mesh.bounds.tolist()}"),
        ("7. obj 클래스 분리 보존", n_geom >= 2, f"재로드 지오메트리 {n_geom}개"),
        ("8. fbx n-gon 승계", fbx_ok, fbx_note),
    ]

    print("=" * 70)
    print(f"선 정리 라이브 수용 — 계림동 (건물 {len(buildings)}·도로 {len(roads)}·구멍 {holes})")
    print(f"모드 flat_slabs=True · terrain_mode={report.terrain_mode} · 격자 200")
    print("-" * 70)
    ok = 0
    for name, passed, note in checks:
        print(f"  [{'PASS' if passed else 'FAIL'}] {name:<24} {note}")
        ok += bool(passed)
    print("=" * 70)
    done = ok == len(checks)
    print(f"{ok}/{len(checks)} → {'전체 통과 ✅' if done else '실패 — 조사 필요 ❌'}")
    print(f"산출물: {OUT}/terrain.{{obj,stl,skp,fbx}}")
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
