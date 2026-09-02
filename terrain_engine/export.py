"""3D/CAD 파일 출력. 스펙 §1 출력 계약 — 4개 파일, DXF 단위는 미터($INSUNITS=6)."""
import os

import ezdxf
import trimesh


def _new_dxf():
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6  # 6 = meters — CAD에서 1:1 축척의 핵심
    return doc


BUILDING_COLOR = "#f2ede1"   # 채색 모드 건물 웜화이트 (스펙 §1)


def _hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _material(name, hex_color):
    return trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.SimpleMaterial(
            name=name, diffuse=_hex_rgb(hex_color) + (255,)))


def export_mesh_files(mesh, out_dir, formats, buildings=None, cadastre=None,
                      face_classes=None):
    """지형(+선택 건물/지적/피복)을 formats 3D 포맷으로 저장. -> {"obj": path, ...}

    face_classes(피복 분류)가 있으면 obj·mesh_dxf가 채색 모드로 출력(스펙 §1).
    """
    buildings = buildings or []
    cadastre = cadastre or []
    files = {}
    if "obj" in formats:
        p = os.path.join(out_dir, "terrain.obj")
        _export_obj(mesh, buildings, p, face_classes)
        files["obj"] = p
    if "stl" in formats:
        p = os.path.join(out_dir, "terrain.stl")
        _export_stl(mesh, buildings, p)
        files["stl"] = p
    if "mesh_dxf" in formats:
        p = os.path.join(out_dir, "terrain_mesh.dxf")
        _export_mesh_dxf(mesh, buildings, cadastre, p, face_classes)
        files["mesh_dxf"] = p
    return files


def _faces_to_3dface(msp, mesh, layer):
    for f in mesh.faces:
        pts = [tuple(mesh.vertices[i]) for i in f]
        e = msp.add_3dface([pts[0], pts[1], pts[2], pts[2]])
        e.dxf.layer = layer


def _export_mesh_dxf(mesh, buildings, cadastre, path, face_classes=None):
    doc = _new_dxf()
    msp = doc.modelspace()
    if face_classes is None:
        doc.layers.add("TERRAIN", color=8)
        _faces_to_3dface(msp, mesh, "TERRAIN")
    else:
        from .landcover import CLASSES, split_by_class  # 지역 import — 채색 모드에서만 필요
        for cls, sub in split_by_class(mesh, face_classes).items():
            name = f"TERRAIN_{cls.upper()}"
            layer = doc.layers.add(name)
            layer.rgb = _hex_rgb(CLASSES[cls]["color"])   # true color (R2010)
            _faces_to_3dface(msp, sub, name)
    for name, color in [("BUILDING", 3), ("BUILDING_ASSUMED", 1), ("CADASTRE", 2)]:
        doc.layers.add(name, color=color)
    for b in buildings:
        _faces_to_3dface(msp, b["mesh"],
                         "BUILDING_ASSUMED" if b.get("assumed") else "BUILDING")
    for c in cadastre:
        pl = msp.add_polyline3d(c["drape_3d"])   # varying z → 3D 폴리라인
        pl.dxf.layer = "CADASTRE"
    doc.saveas(path)


def _export_obj(mesh, buildings, path, face_classes=None):
    """채색 모드(face_classes)면 항상 Scene+MTL. 아니면 기존 경로(하위호환)."""
    if face_classes is None:
        if not buildings:
            mesh.export(path)
            return
        sc = trimesh.Scene()
        sc.add_geometry(mesh, geom_name="TERRAIN")
        for i, b in enumerate(buildings):
            sc.add_geometry(b["mesh"], geom_name=f"BUILDING_{i}")
        sc.export(path)
        return
    from .landcover import CLASSES, split_by_class  # 지역 import — 채색 모드에서만 필요
    sc = trimesh.Scene()
    for cls, sub in split_by_class(mesh, face_classes).items():
        name = f"TERRAIN_{cls.upper()}"
        sub.visual = _material(name, CLASSES[cls]["color"])
        sc.add_geometry(sub, geom_name=name)
    if buildings:
        bmesh = trimesh.util.concatenate([b["mesh"] for b in buildings])
        bmesh.visual = _material("BUILDING", BUILDING_COLOR)
        sc.add_geometry(bmesh, geom_name="BUILDING")
    sc.export(path)


def _export_stl(mesh, buildings, path):
    """STL은 레이어·그룹 없음 → 지형+건물 병합."""
    if not buildings:
        mesh.export(path)
        return
    merged = trimesh.util.concatenate([mesh] + [b["mesh"] for b in buildings])
    merged.export(path)


def export_contour_dxf(contours, out_dir):
    """등고선을 LWPOLYLINE DXF로 저장. 주곡선/계곡선 레이어 분리. -> path"""
    p = os.path.join(out_dir, "terrain_contour.dxf")
    doc = _new_dxf()
    doc.layers.add("CONTOUR_MINOR", color=8)  # 주곡선 — 색으로 구분(선굵기는 CAD에서 스타일링)
    doc.layers.add("CONTOUR_MAJOR", color=1)  # 계곡선 — 색으로 구분(선굵기는 CAD에서 스타일링)
    msp = doc.modelspace()
    for c in contours:
        pl = msp.add_lwpolyline(c["points"])
        pl.dxf.layer = "CONTOUR_MAJOR" if c["is_major"] else "CONTOUR_MINOR"
        pl.dxf.elevation = c["level"]  # 등고선이 놓인 높이(m)
    doc.saveas(p)
    return p


def export_siteplan_dxf(buildings, parcels, contours, out_dir):
    """2D 배치도: 건물 풋프린트(+홀) + 지적 경계 + 지번 TEXT + 등고선. -> path"""
    import numpy as np  # 지역 import — 라벨 중심 계산용
    p = os.path.join(out_dir, "terrain_siteplan.dxf")
    doc = _new_dxf()
    for name, color in [("BUILDING", 3), ("CADASTRE", 2), ("CADASTRE_LABEL", 4),
                        ("CONTOUR_MINOR", 8), ("CONTOUR_MAJOR", 1)]:
        doc.layers.add(name, color=color)
    msp = doc.modelspace()
    for b in buildings:
        msp.add_lwpolyline(b["footprint_2d"], close=True).dxf.layer = "BUILDING"
        for hole in b.get("holes_2d", []):
            msp.add_lwpolyline(hole, close=True).dxf.layer = "BUILDING"
    for c in parcels:
        msp.add_lwpolyline(c["boundary_2d"], close=True).dxf.layer = "CADASTRE"
        if c.get("jibun"):
            pts = np.asarray(c["boundary_2d"])
            cx, cy = float(pts[:, 0].mean()), float(pts[:, 1].mean())
            t = msp.add_text(str(c["jibun"]), height=1.5,
                             dxfattribs={"layer": "CADASTRE_LABEL"})
            t.set_placement((cx, cy))
    for c in contours:
        layer = "CONTOUR_MAJOR" if c["is_major"] else "CONTOUR_MINOR"
        pl = msp.add_lwpolyline(c["points"]); pl.dxf.layer = layer
        pl.dxf.elevation = c["level"]
    doc.saveas(p)
    return p
