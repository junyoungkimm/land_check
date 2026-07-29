"""3D/CAD 파일 출력. 스펙 §1 출력 계약 — 4개 파일, DXF 단위는 미터($INSUNITS=6)."""
import os

import ezdxf


def _new_dxf():
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6  # 6 = meters — CAD에서 1:1 축척의 핵심
    return doc


def export_mesh_files(mesh, out_dir, formats):
    """메쉬를 formats에 명시된 3D 포맷으로 저장. -> {"obj": path, ...}"""
    files = {}
    if "obj" in formats:
        p = os.path.join(out_dir, "terrain.obj")
        mesh.export(p)
        files["obj"] = p
    if "stl" in formats:
        p = os.path.join(out_dir, "terrain.stl")
        mesh.export(p)
        files["stl"] = p
    if "mesh_dxf" in formats:
        p = os.path.join(out_dir, "terrain_mesh.dxf")
        doc = _new_dxf()
        msp = doc.modelspace()
        for f in mesh.faces:
            pts = [tuple(mesh.vertices[i]) for i in f]
            msp.add_3dface([pts[0], pts[1], pts[2], pts[2]])  # 삼각형: 4번째=3번째
        doc.saveas(p)
        files["mesh_dxf"] = p
    return files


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
