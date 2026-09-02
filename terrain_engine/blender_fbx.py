"""Blender 내부 실행 전용 — obj를 FBX(바이너리)로 변환.

사용: <blender> -b --factory-startup --python-exit-code 1 \
        -P terrain_engine/blender_fbx.py -- <in.obj> <out.fbx>
bpy는 Blender 내장 모듈 — 엔진 파이썬 런타임에서 이 파일을 임포트하지 말 것.
"""
import sys

import bpy


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    obj_path, fbx_path = argv
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if hasattr(bpy.ops.wm, "obj_import"):        # Blender 4.x
        bpy.ops.wm.obj_import(filepath=obj_path)
    else:                                        # Blender 3.x
        bpy.ops.import_scene.obj(filepath=obj_path)
    bpy.ops.export_scene.fbx(filepath=fbx_path, use_selection=False,
                             path_mode="COPY", embed_textures=False)
    print(f"fbx 변환 완료: {fbx_path}")


main()
