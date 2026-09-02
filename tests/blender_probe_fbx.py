"""Blender 내부 실행 전용 — fbx 임포트 후 메쉬 오브젝트명·치수를 stdout으로.

사용: <blender> -b --factory-startup --python-exit-code 1 \
        -P tests/blender_probe_fbx.py -- <in.fbx>
"""
import json
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=argv[0])
out = {"objects": {o.name: list(o.dimensions)
                   for o in bpy.data.objects if o.type == "MESH"},
       "n_materials": len(bpy.data.materials)}
print("PROBE:" + json.dumps(out))
