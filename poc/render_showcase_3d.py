"""랜딩 쇼케이스 3D 매싱 렌더 — Blender 내부 실행(신뢰 경로, 얼룩 없음).

render_showcase.render_model_3d 가 subprocess 로 호출한다. 왜 Blender 인가:
  기존 trimesh.load + matplotlib(Poly3DCollection) 경로는 드레이프된 n-gon(선 정리로
  병합된 공면 삼각형)을 슬리버 삼각형으로 나이브 fan 분할하고, matplotlib 은 실제
  깊이버퍼 없이 per-face 램버트 셰이딩을 해 바닥에 소금후추 '얼룩'이 생긴다. 지오메트리는
  무결(skp/obj/fbx/3ds 실파일은 깨끗) — 순전히 렌더 경로 아티팩트.
  Blender 는 n-gon 을 견고하게 테셀 + 실제 z-buffer → 바닥이 깨끗하다(실측 A/B 검증).
  poc/render_qa.py 와 동형이되, 랜딩 마케팅용이라 투명 배경 + 오블리크 카메라를 쓴다.

사용: blender -b -P poc/render_showcase_3d.py -- <obj> <out.png> [elev] [azim]
"""
import math
import sys

import bpy
from mathutils import Vector


def _import(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.obj_import(filepath=path, up_axis="Z", forward_axis="Y")
    return [o for o in bpy.data.objects if o.type == "MESH"]


def _triangulate_beauty(meshes):
    """belt-and-suspenders — Blender 는 나이브든 BEAUTY든 깨끗하지만 명시해 둔다."""
    for o in meshes:
        m = o.modifiers.new("tri", "TRIANGULATE")
        m.ngon_method = "BEAUTY"
        m.quad_method = "BEAUTY"
        m.min_vertices = 4
        with bpy.context.temp_override(object=o):
            bpy.ops.object.modifier_apply(modifier=m.name)


def _bounds(meshes):
    mn = Vector((1e18, 1e18, 1e18)); mx = -mn.copy()
    for o in meshes:
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            mn = Vector((min(mn.x, w.x), min(mn.y, w.y), min(mn.z, w.z)))
            mx = Vector((max(mx.x, w.x), max(mx.y, w.y), max(mx.z, w.z)))
    return mn, mx


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    obj, out_png = argv[0], argv[1]
    elev = float(argv[2]) if len(argv) > 2 else 27.0
    azim = float(argv[3]) if len(argv) > 3 else -57.0

    meshes = _import(obj)
    _triangulate_beauty(meshes)
    mn, mx = _bounds(meshes)
    center = (mn + mx) / 2
    span = max((mx - mn).x, (mx - mn).y)
    diag = (mx - mn).length

    # 오블리크 직교 카메라 — matplotlib view_init(elev,azim) 과 유사한 매싱 룩.
    e = math.radians(elev); a = math.radians(azim)
    d = Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))
    cam_d = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cam_d)
    bpy.context.scene.collection.objects.link(cam)
    cam_d.type = "ORTHO"
    cam_d.ortho_scale = span * 1.18
    cam.location = center + d * max(diag * 3, 2000.0)
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam_d.clip_start = 0.1
    cam_d.clip_end = max(50000.0, diag * 10)
    bpy.context.scene.camera = cam

    sl = bpy.data.lights.new("s", "SUN"); sl.energy = 3.0
    so = bpy.data.objects.new("s", sl)
    bpy.context.scene.collection.objects.link(so)
    so.rotation_euler = (math.radians(50), 0, math.radians(40))

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"             # 법선 셰이딩 — 매싱 입체
    sc.display.shading.color_type = "MATERIAL"      # obj mtl 클래스 색
    sc.display.shading.show_shadows = False         # 거짓 '검은 파편' 방지
    sc.display.shading.show_cavity = False
    sc.render.film_transparent = True               # 투명 배경(랜딩에 바로 올림)
    sc.render.resolution_x = 1800
    sc.render.resolution_y = 1300
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.filepath = out_png
    bpy.ops.render.render(write_still=True)
    print(f"rendered {out_png} (elev={elev} azim={azim} meshes={len(meshes)})")


main()
