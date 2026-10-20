"""신뢰 가능한 눈확인(QA) 3D 렌더 — Blender 내부 실행 전용.

왜 이 스크립트가 필요한가(2026-10-20 road-face-swap 조사 교훈):
  순진하게 `blender -b` 로 딜리버러블 obj/fbx 를 임포트해 렌더하면 **없는 얼룩·파편이
  보인다.** 두 가지 거짓 아티팩트 때문:
    (1) facemerge 가 공면 삼각형을 n-gon(선 정리)으로 병합하는데, Blender/trimesh 의
        OBJ 임포터가 이 **오목 n-gon(특히 모든 도로를 덮는 중심선/마킹 리본)을 나이브하게
        삼각분할**해 폴리곤 밖으로 삐져나오는 삼각형 → z-fighting 같은 얼룩.
        → 임포트 후 Triangulate(ngon=BEAUTY) 로 재삼각분할하면 사라진다(실측 검증).
        실무자 SketchUp/3ds Max 는 n-gon 을 견고하게 테셀하므로 애초에 안 보인다. 3ds 는
        삼각형 전용이라 구조상 발생 불가.
    (2) 캐스트 그림자 + 캐비티를 켜면 밀집 건물 틈이 검게 칠해져 '파편 덩어리'처럼 보인다.
        그림자는 모델에 없는 렌더 설정일 뿐 → 기본 OFF. 형상은 법선 셰이딩으로 본다.

따라서 신뢰 QA 기본값 = Triangulate(BEAUTY) + 법선 셰이딩 + 그림자/캐비티 OFF + 클래스 색.

사용:
  blender -b -P poc/render_qa.py -- <model.obj|fbx> <out.png> [view] [shadows]
    view    : persp(기본, 3/4 투시) | top(직교 탑다운, 도로 커버리지 확인용)
    shadows : 0(기본, 신뢰) | 1(발표용 — 그림자/캐비티 ON, 거짓 어두움 주의)
"""
import math
import sys

import bpy
from mathutils import Vector


def _import(path):
    ext = path.lower().rsplit(".", 1)[-1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext == "obj":
        bpy.ops.wm.obj_import(filepath=path, up_axis="Z", forward_axis="Y")
    elif ext == "fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        raise SystemExit(f"지원 안 함: .{ext} (obj/fbx만. 3ds는 삼각형 전용이라 QA 불필요)")
    return [o for o in bpy.data.objects if o.type == "MESH"]


def _triangulate_beauty(meshes):
    """나이브 n-gon 테셀 아티팩트 제거 — Blender 양질(BEAUTY) 삼각분할로 교체."""
    for o in meshes:
        m = o.modifiers.new("tri", "TRIANGULATE")
        m.ngon_method = "BEAUTY"
        m.quad_method = "BEAUTY"
        m.min_vertices = 4
        with bpy.context.temp_override(object=o):
            bpy.ops.object.modifier_apply(modifier=m.name)


def _bounds(meshes):
    mn = Vector((1e18, 1e18, 1e18))
    mx = -mn.copy()
    for o in meshes:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn = Vector((min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)))
            mx = Vector((max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)))
    return mn, mx


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    path, out_png = argv[0], argv[1]
    view = argv[2] if len(argv) > 2 else "persp"
    shadows = (len(argv) > 3 and argv[3] == "1")

    meshes = _import(path)
    _triangulate_beauty(meshes)
    mn, mx = _bounds(meshes)
    center = (mn + mx) / 2
    diag = (mx - mn).length
    span = max((mx - mn).x, (mx - mn).y)

    cam_d = bpy.data.cameras.new("c")
    cam = bpy.data.objects.new("c", cam_d)
    bpy.context.scene.collection.objects.link(cam)
    if view == "top":
        cam_d.type = "ORTHO"
        cam_d.ortho_scale = span * 1.05
        cam.location = center + Vector((0, 0, max(1000.0, span)))
        cam.rotation_euler = (0, 0, 0)
    else:
        dist = diag * 0.85
        cam.location = center + Vector((dist * 0.55, -dist * 0.75, dist * 0.55))
        cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
        cam_d.lens = 48
    cam_d.clip_start = 0.1
    cam_d.clip_end = max(50000.0, diag * 6)
    bpy.context.scene.camera = cam

    sl = bpy.data.lights.new("s", "SUN")
    sl.energy = 3.2
    so = bpy.data.objects.new("s", sl)
    bpy.context.scene.collection.objects.link(so)
    so.rotation_euler = (math.radians(55), 0, math.radians(35))
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = False
    w.color = (0.82, 0.84, 0.86)

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"             # 법선 셰이딩 — 형상은 보이되
    sc.display.shading.color_type = "MATERIAL"      # 클래스 색
    sc.display.shading.show_shadows = shadows       # 기본 OFF — 거짓 '검은 파편' 방지
    sc.display.shading.show_cavity = shadows
    sc.render.resolution_x = 1600
    sc.render.resolution_y = 1100 if view == "persp" else 1600
    sc.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"rendered {out_png} (view={view} shadows={shadows} meshes={len(meshes)})")


main()
