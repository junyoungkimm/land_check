"""3D/CAD 파일 출력. 스펙 §1 출력 계약 — 4개 파일, DXF 단위는 미터($INSUNITS=6)."""
import os
import shutil
import struct
import subprocess
import tempfile

import ezdxf
import numpy as np
import trimesh

from .facemerge import merge_submesh


def _new_dxf():
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 6  # 6 = meters — CAD에서 1:1 축척의 핵심
    return doc


BUILDING_COLOR = "#f2ede1"   # 채색 모드 건물 웜화이트 (스펙 §1)

MARKING_COLORS = {"marking_white": "#ffffff", "marking_yellow": "#f2c200",
                  "road_centerline": "#00c8c8"}   # 중심선(시안) — 솔리드 색 overlay 클래스


def _pavement_color(cls):
    """드레이프/마킹 클래스 → hex 색. 마킹은 MARKING_COLORS, 그 외 landcover CLASSES."""
    if cls in MARKING_COLORS:
        return MARKING_COLORS[cls]
    from .landcover import CLASSES
    return CLASSES[cls]["color"]


def _merge_pavements(pavements):
    """드레이프 면 [{"class","mesh"}] → {cls: 병합 Trimesh}. obj·mesh_dxf·skp 공유."""
    by_cls = {}
    for p in pavements:
        by_cls.setdefault(p["class"], []).append(p["mesh"])
    return {cls: trimesh.util.concatenate(ms) for cls, ms in by_cls.items()}


def _class_groups(mesh, buildings, face_classes=None, pavements=None):
    """클래스별 (name, submesh, rgb_or_None) 그룹. skp·3ds 공유. 순서 고정:
    TERRAIN(_CLS) → 포장면(병합) → BUILDING. plain 모드 TERRAIN/BUILDING은 rgb=None."""
    buildings = buildings or []
    pavements = pavements or []
    groups = []
    # 색 규칙은 '무엇이냐(건물·바닥·도로)'로 정해진다 — 모양(flat/drape) 무관. 포장면이나
    # 채색지형이 있으면 바닥·건물도 각자 색을 받아 drape와 통일한다(정합성). 둘 다 없는
    # 진짜 plain(지형만)만 무색 유지(하위호환: 3ds plain=재질 없음).
    colored = face_classes is not None or bool(pavements)
    if face_classes is None:
        from .landcover import CLASSES                 # 지역 import
        terrain_rgb = _hex_rgb(CLASSES["ground"]["color"]) if colored else None
        groups.append(("TERRAIN", mesh, terrain_rgb))
    else:
        from .landcover import CLASSES, split_by_class  # 지역 import — 채색 모드에서만
        for cls, sub in split_by_class(mesh, face_classes).items():
            groups.append((f"TERRAIN_{cls.upper()}", sub,
                           _hex_rgb(CLASSES[cls]["color"])))
    for cls, pmesh in _merge_pavements(pavements).items():   # 빈 dict면 no-op
        groups.append((cls.upper(), pmesh, _hex_rgb(_pavement_color(cls))))
    if buildings:
        bmesh = trimesh.util.concatenate([b["mesh"] for b in buildings])
        groups.append(("BUILDING", bmesh,
                       _hex_rgb(BUILDING_COLOR) if colored else None))
    return groups


# SketchUp 내부 단위=인치(skp 스펙 Task1 실증) — 미터 좌표에 곱해서 저장한다.
_SKP_SCALE = 39.3701


def _export_skp(mesh, buildings, path, face_classes=None, pavements=None):
    """SketchUp .skp — obj Scene과 동일 구조(클래스별 컴포넌트+재질). 스펙 2026-09-02.

    openskp는 지연 임포트: 다른 포맷 사용자는 미설치와 무관하게 동작.
    OpenSKP 제약(Task1 실증): add_material 전부 → add_component_definition(면 포함)
    전부 → add_instance 전부 3단계 순서. 인터리브 시 SkpWriteError.
    면은 facemerge.merge_submesh로 coplanar 삼각형을 병합한 n-gon(홀 전달) — 삼각분할
    엣지 제거(선 정리). add_face에 넘기는 단위는 병합 면이라 n_skip도 병합 면 기준.
    퇴화 면 방어(Task2 실증): 면적≈0 슬리버는 평면성 오판으로 SkpWriteError → 무손실 스킵.
    -> 스킵한 퇴화 면 수.
    """
    try:
        from openskp import SkpWriteError, create
    except ImportError as e:
        raise ImportError(
            "skp 내보내기에는 openskp 필요 — pip install openskp") from e
    pavements = pavements or []
    builder = create()

    groups = _class_groups(mesh, buildings, face_classes, pavements)

    mats = {name: (builder.add_material(name, rgb) if rgb is not None else None)
            for name, _sub, rgb in groups}
    comps = {}
    n_skip = 0
    for name, sub, _rgb in groups:
        mat = mats[name]
        with builder.add_component_definition(name) as comp:
            for face in merge_submesh(sub):
                ext = [tuple(np.asarray(p) * _SKP_SCALE) for p in face["exterior"]]
                holes = [[tuple(np.asarray(p) * _SKP_SCALE) for p in h]
                         for h in face["holes"]]
                kw = {}
                if mat is not None:
                    kw["material"] = mat
                if holes:
                    kw["holes"] = holes
                try:
                    comp.add_face(ext, **kw)
                except SkpWriteError:
                    n_skip += 1                     # 퇴화(슬리버) 면 — 무손실 스킵
        comps[name] = comp
    for name, _sub, _rgb in groups:
        builder.add_instance(comps[name], translation=(0, 0, 0))
    builder.save(path)
    return n_skip


_3DS_MAX_FACES = 21845   # 65535 // 3 — 리맵 후 고유 정점도 ≤65535 보장


def _chunk(chunk_id, data):
    """3DS 청크 = id(uint16 LE) + 전체길이(uint32 LE, 헤더 6바이트 포함) + 데이터."""
    return struct.pack("<HI", chunk_id, len(data) + 6) + data


def _cstr(s):
    return s.encode("ascii", "replace") + b"\x00"


def _export_3ds(mesh, buildings, path, face_classes=None, pavements=None):
    """Autodesk .3ds — FBX/skp와 동일 클래스 구조(명명 오브젝트+평면색). 외부 의존 0.

    MAIN(0x4D4D)→[M3D_VERSION]+EDIT(0x3D3D)→[MAT_ENTRY*]+[NAMED_OBJECT*].
    각 그룹=NAMED_OBJECT→TRIMESH→VERTLIST+FACELIST[+MAT_GROUP]. 색 있는 그룹만 재질.
    16비트 정점/면 한계 → 65535 초과 그룹은 면 배치로 분할(이름 .NNN 유일화).
    좌표 미터 그대로(Z-up) — skp 인치 스케일과 달리 스케일 안 함.
    trimesh는 3ds 임포트 미지원 → 검증은 테스트의 _read_3ds 청크 파서.
    """
    groups = _class_groups(mesh, buildings, face_classes, pavements)
    used_names = set()

    def _unique(name):
        if name not in used_names:
            used_names.add(name)
            return name
        i = 1
        while f"{name}.{i:03d}" in used_names:
            i += 1
        n = f"{name}.{i:03d}"
        used_names.add(n)
        return n

    materials = b""
    objects = b""
    mat_seen = set()
    for name, sub, rgb in groups:
        if rgb is not None and name not in mat_seen:   # 재질은 그룹명 1개(분할 오브젝트 공유)
            body = _chunk(0xA000, _cstr(name)) + \
                _chunk(0xA020, _chunk(0x0011, bytes(rgb)))
            materials += _chunk(0xAFFF, body)
            mat_seen.add(name)
        faces = np.asarray(sub.faces)
        n_batches = max(1, (len(faces) + _3DS_MAX_FACES - 1) // _3DS_MAX_FACES)
        for b in range(n_batches):
            fsl = faces[b * _3DS_MAX_FACES:(b + 1) * _3DS_MAX_FACES]
            uniq, inv = np.unique(fsl, return_inverse=True)   # 쓰인 정점만 0부터 리맵
            verts = np.asarray(sub.vertices[uniq], dtype="<f4")
            tris = inv.reshape(-1, 3).astype("<u2")
            vert_data = struct.pack("<H", len(verts)) + verts.tobytes()
            face_arr = np.zeros((len(tris), 4), dtype="<u2")
            face_arr[:, :3] = tris                            # 4번째=flag=0
            face_data = struct.pack("<H", len(tris)) + face_arr.tobytes()
            if rgb is not None:                               # MAT_GROUP(0x4130)
                mg = _cstr(name) + struct.pack("<H", len(tris)) + \
                    np.arange(len(tris), dtype="<u2").tobytes()
                face_data += _chunk(0x4130, mg)
            tri = _chunk(0x4110, vert_data) + _chunk(0x4120, face_data)
            oname = _unique(name)
            objects += _chunk(0x4000, _cstr(oname) + _chunk(0x4100, tri))
    edit = materials + objects
    main = _chunk(0x0002, struct.pack("<I", 3)) + _chunk(0x3D3D, edit)
    with open(path, "wb") as f:
        f.write(_chunk(0x4D4D, main))


def _hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def _material(name, hex_color):
    return trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.SimpleMaterial(
            name=name, diffuse=_hex_rgb(hex_color) + (255,)))


def _texture_material(name, cls, vertices):
    """절차적 텍스처 재질 + 월드좌표 planar UV. _material(단색)과 대칭."""
    from .texture import make_texture, planar_uv  # 지역 import — 텍스처 모드에서만
    return trimesh.visual.TextureVisuals(
        uv=planar_uv(vertices),
        material=trimesh.visual.material.SimpleMaterial(
            name=name, image=make_texture(cls)))


def export_mesh_files(mesh, out_dir, formats, buildings=None, cadastre=None,
                      face_classes=None, texture=False, pavements=None, warnings=None):
    """지형(+선택 건물/지적/피복/포장면)을 formats 3D 포맷으로 저장. -> {"obj": path, ...}

    face_classes(피복 분류)가 있으면 obj·mesh_dxf가 채색 모드로 출력(스펙 §1).
    texture=True면 obj 채색 모드가 단색 대신 절차적 텍스처 재질을 사용(피복 필요).
    pavements(드레이프 포장면 [{"class","mesh"}])는 obj·mesh_dxf·stl·skp에 크리스프 면으로 추가.
    warnings(list) 주면 skp 퇴화 면 스킵 등 비치명 경고를 append.
    """
    buildings = buildings or []
    cadastre = cadastre or []
    pavements = pavements or []
    files = {}
    if "obj" in formats:
        p = os.path.join(out_dir, "terrain.obj")
        _export_obj(mesh, buildings, p, face_classes, texture, pavements)
        files["obj"] = p
    if "stl" in formats:
        p = os.path.join(out_dir, "terrain.stl")
        _export_stl(mesh, buildings, p, pavements)
        files["stl"] = p
    if "mesh_dxf" in formats:
        p = os.path.join(out_dir, "terrain_mesh.dxf")
        _export_mesh_dxf(mesh, buildings, cadastre, p, face_classes, pavements)
        files["mesh_dxf"] = p
    if "skp" in formats:
        p = os.path.join(out_dir, "terrain.skp")
        n_skip = _export_skp(mesh, buildings, p, face_classes, pavements)
        if n_skip and warnings is not None:
            warnings.append(f"skp: 퇴화 면 {n_skip}개 스킵(평면성 오판 — 무손실)")
        files["skp"] = p
    if "3ds" in formats:
        p = os.path.join(out_dir, "terrain.3ds")
        _export_3ds(mesh, buildings, p, face_classes, pavements)
        files["3ds"] = p
    if "fbx" in formats:
        fbx = os.path.join(out_dir, "terrain.fbx")
        if "obj" in formats:
            _export_fbx(files["obj"], fbx)        # 실물 obj 재사용
        else:
            # 임시 obj+mtl+클래스별 png를 격리 디렉터리에 만들어 fbx로 임베드 —
            # out_dir엔 fbx만 남고 임시물은 디렉터리째 자동 삭제(스펙 §4).
            with tempfile.TemporaryDirectory() as td:
                tmp_obj = os.path.join(td, "terrain.obj")
                _export_obj(mesh, buildings, tmp_obj, face_classes, texture, pavements)
                _export_fbx(tmp_obj, fbx)
        files["fbx"] = fbx
    return files


def _faces_to_3dface(msp, mesh, layer):
    for f in mesh.faces:
        pts = [tuple(mesh.vertices[i]) for i in f]
        e = msp.add_3dface([pts[0], pts[1], pts[2], pts[2]])
        e.dxf.layer = layer


def _export_mesh_dxf(mesh, buildings, cadastre, path, face_classes=None, pavements=None):
    pavements = pavements or []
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
    if pavements:
        for cls, pmesh in _merge_pavements(pavements).items():
            name = cls.upper()                    # ROAD / PARKING / MARKING_* (드레이프 전용 레이어)
            layer = doc.layers.add(name)
            layer.rgb = _hex_rgb(_pavement_color(cls))
            _faces_to_3dface(msp, pmesh, name)
    doc.saveas(path)


def _export_obj(mesh, buildings, path, face_classes=None, texture=False, pavements=None):
    """texture=False(단색/무채색 공통)면 n-gon obj(_objwriter, 선 정리). texture=True는
    기존 Scene+절차적 텍스처 경로(_export_obj_textured)로 그대로."""
    pavements = pavements or []
    if texture:
        return _export_obj_textured(mesh, buildings, path, face_classes, texture, pavements)
    from ._objwriter import write_obj
    groups = _class_groups(mesh, buildings, face_classes, pavements)
    write_obj([(name, merge_submesh(sub), rgb) for name, sub, rgb in groups], path)


def _export_obj_textured(mesh, buildings, path, face_classes, texture, pavements):
    """채색 모드(face_classes)면 Scene+MTL. texture=True면 절차적 텍스처. pavements=드레이프 면."""
    if face_classes is None:
        if not buildings and not pavements:
            mesh.export(path)
            return
        sc = trimesh.Scene()
        sc.add_geometry(mesh, geom_name="TERRAIN")
        for i, b in enumerate(buildings):
            name = f"BUILDING_{i}"
            if pavements:
                # pavements가 섞이면(예: flat_slabs) 무재질 오브젝트(TERRAIN+건물들)가
                # obj 재로드(trimesh group_material) 시 하나로 합쳐져 건물명이 사라진다.
                # 재질 있는 포장면과 대칭으로 건물에도 재질을 줘 개별 이름을 보존한다.
                # pavements 없는 기존 경로(하위호환)는 건드리지 않는다.
                b["mesh"].visual = _material(name, BUILDING_COLOR)
            sc.add_geometry(b["mesh"], geom_name=name)
        for cls, pmesh in _merge_pavements(pavements).items():
            name = cls.upper()                      # ROAD / PARKING / MARKING_* — stl·mesh_dxf와 대칭
            solid = _material(name, _pavement_color(cls))
            pmesh.visual = (solid if (not texture or cls in MARKING_COLORS)
                            else _texture_material(name, cls, pmesh.vertices))
            sc.add_geometry(pmesh, geom_name=name)
        sc.export(path)
        return
    from .landcover import CLASSES, split_by_class  # 지역 import — 채색 모드에서만 필요
    sc = trimesh.Scene()
    for cls, sub in split_by_class(mesh, face_classes).items():
        name = f"TERRAIN_{cls.upper()}"
        sub.visual = (_texture_material(name, cls, sub.vertices) if texture
                      else _material(name, CLASSES[cls]["color"]))
        sc.add_geometry(sub, geom_name=name)
    for cls, pmesh in _merge_pavements(pavements).items():
        name = cls.upper()                         # ROAD / PARKING / MARKING_*
        solid = _material(name, _pavement_color(cls))
        pmesh.visual = (solid if (not texture or cls in MARKING_COLORS)
                        else _texture_material(name, cls, pmesh.vertices))
        sc.add_geometry(pmesh, geom_name=name)
    if buildings:
        bmesh = trimesh.util.concatenate([b["mesh"] for b in buildings])
        bmesh.visual = _material("BUILDING", BUILDING_COLOR)
        sc.add_geometry(bmesh, geom_name="BUILDING")
    sc.export(path)


def _export_stl(mesh, buildings, path, pavements=None):
    """STL은 레이어·그룹 없음 → 지형+건물+포장면 병합."""
    pavements = pavements or []
    parts = [mesh] + [b["mesh"] for b in buildings] + [p["mesh"] for p in pavements]
    trimesh.util.concatenate(parts).export(path)


_BLENDER_FBX_SCRIPT = os.path.join(os.path.dirname(__file__), "blender_fbx.py")


def _find_blender():
    """Blender 실행 파일 탐색: BLENDER_PATH → PATH → macOS 기본. 없으면 None."""
    cand = os.environ.get("BLENDER_PATH")
    if cand and os.path.exists(cand):
        return cand
    p = shutil.which("blender")
    if p:
        return p
    mac = "/Applications/Blender.app/Contents/MacOS/Blender"
    return mac if os.path.exists(mac) else None


def _export_fbx(obj_path, fbx_path):
    """obj → FBX 바이너리(Blender 헤드리스). 스펙 2026-09-02 fbx §2·§4.

    --python-exit-code 1이 실패 감지의 전제(기본은 예외에도 종료코드 0).
    """
    blender = _find_blender()
    if blender is None:
        raise RuntimeError(
            "fbx 내보내기에는 Blender 필요 — brew install --cask blender "
            "또는 BLENDER_PATH 설정")
    cmd = [blender, "-b", "--factory-startup", "--python-exit-code", "1",
           "-P", _BLENDER_FBX_SCRIPT, "--", obj_path, fbx_path]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired as e:
        raise RuntimeError("Blender fbx 변환 타임아웃(600초 초과)") from e
    if r.returncode != 0:                       # Blender는 트레이스백을 stdout에도 흘림 → 둘 다 노출
        raise RuntimeError(
            f"Blender fbx 변환 실패(코드 {r.returncode})\n"
            f"[stdout]\n{r.stdout[-2000:]}\n[stderr]\n{r.stderr[-2000:]}")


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


# 드레이프 클래스 → siteplan DXF 레이어 색(ACI). 실무자 CAD 도면용(도로·인도·주차·마킹).
_PAVE_ACI = {"road": 8, "sidewalk": 30, "parking": 9,
             "marking_white": 7, "marking_yellow": 2}
# 피복 분류 클래스(녹지·하천·산림) → 클린 폴리곤 레이어 색(ACI).
_LC_ACI = {"green": 3, "water": 5, "forest": 94}
# 2D 채색 평면 HATCH 채움색(RGB) — 실무자 '탑뷰 채색'용(자리표시, 실무자가 map 교체).
_COLORPLAN_RGB = {
    "ground": (236, 233, 226), "green": (127, 192, 106), "water": (74, 163, 224),
    "forest": (46, 125, 50), "road": (74, 74, 74), "sidewalk": (224, 176, 122),
    "parking": (138, 138, 138), "building": (185, 179, 168),
}


def export_colorplan_dxf(buildings, pavements, landcover_polys, out_dir, extent=None):
    """2D 채색 평면 — 클래스별 SOLID HATCH(클린 경계·삼각형 없음). 실무자 '탑뷰 채색' 파일. -> path

    삼각 메쉬(mesh_dxf) 대체: 도로·인도(드레이프 footprint)·녹지·하천(원본 링)·건물(풋프린트)을
    클래스별 색면(HATCH)으로. 색은 자리표시 — 실무자가 클래스별 map 적용. 가벼운 순수 2D.
    """
    pavements = pavements or []
    landcover_polys = landcover_polys or {}
    p = os.path.join(out_dir, "terrain_colorplan.dxf")
    doc = _new_dxf()
    msp = doc.modelspace()
    seen = set()

    def _hatch(points, layer, cls, holes=None):
        if layer not in seen:
            doc.layers.add(layer)
            seen.add(layer)
        h = msp.add_hatch()
        h.dxf.layer = layer
        h.rgb = _COLORPLAN_RGB.get(cls, (200, 200, 200))
        h.paths.add_polyline_path(points, is_closed=True, flags=1)   # 외곽
        for hole in (holes or []):
            h.paths.add_polyline_path(hole, is_closed=True, flags=0)  # 홀

    if extent:                                     # 배경 ground(대상지 사각형)
        x0, y0, x1, y1 = extent
        _hatch([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], "GROUND", "ground")
    for cls, rings in landcover_polys.items():     # 녹지·하천·산림(원본 클린 경계)
        for ring in rings:
            _hatch(list(ring), cls.upper(), cls)
    for cls, geom in _pavement_footprints_2d(pavements).items():   # 도로·인도·주차
        if cls == "road_centerline":        # 중심선은 색면 아님 — siteplan 단일선만
            continue
        polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
        for pg in polys:
            _hatch(list(pg.exterior.coords), cls.upper(), cls,
                   holes=[list(i.coords) for i in pg.interiors])
    for b in buildings:                            # 건물 풋프린트(+홀)
        _hatch(list(b["footprint_2d"]), "BUILDING", "building",
               holes=[list(h) for h in (b.get("holes_2d") or [])])
    doc.saveas(p)
    return p


def _pavement_footprints_2d(pavements):
    """드레이프 면 [{"class","mesh"}] → {cls: shapely (Multi)Polygon} 2D 외곽(xy union).

    드레이프 메쉬는 지형 순응 3D 삼각망 → z 버리고 삼각형 union으로 클래스 footprint 복원
    (#1 carve 반영된 최종 형상). 평면도용 클린 외곽선.
    """
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    out = {}
    for cls, pmesh in _merge_pavements(pavements).items():
        v = pmesh.vertices[:, :2]
        tris = [Polygon(v[f]) for f in pmesh.faces]
        tris = [t for t in tris if t.is_valid and t.area > 1e-9]
        geom = unary_union(tris)
        if not geom.is_empty:
            out[cls] = geom
    return out


def export_siteplan_dxf(buildings, parcels, contours, out_dir,
                        pavements=None, landcover_polys=None, road_centerlines=None):
    """2D 배치도: 건물+지적+지번+등고선 + 도로·인도 외곽 + 녹지·하천 클린 폴리곤. -> path

    pavements(드레이프 면 [{"class","mesh"}]) → 클래스별 2D 외곽선(ROAD·SIDEWALK…).
    landcover_polys({cls: [ring_2d,...]}, 미터) → 녹지·하천 클린 벡터 폴리곤(GREEN·WATER…).
    실무자 CAD 도면 스타일(4클래스+건물+지적, 삼각 지그재그 아닌 원본 경계선).
    """
    from shapely.geometry import Polygon  # 지역 import — 라벨 내부점 계산용
    pavements = pavements or []
    landcover_polys = landcover_polys or {}
    road_centerlines = road_centerlines or []
    p = os.path.join(out_dir, "terrain_siteplan.dxf")
    doc = _new_dxf()
    for name, color in [("BUILDING", 3), ("CADASTRE", 2), ("CADASTRE_LABEL", 4),
                        ("CONTOUR_MINOR", 8), ("CONTOUR_MAJOR", 1)]:
        doc.layers.add(name, color=color)
    msp = doc.modelspace()
    for cls, rings in landcover_polys.items():         # 녹지·하천 클린 폴리곤(원본 경계)
        name = cls.upper()
        doc.layers.add(name, color=_LC_ACI.get(cls, 3))
        for ring in rings:
            msp.add_lwpolyline(ring, close=True).dxf.layer = name
    pave_fp = _pavement_footprints_2d(pavements)
    for cls, geom in pave_fp.items():                  # 도로·인도 외곽선(클래스별 레이어)
        if cls == "road_centerline":        # 리본 외곽 대신 단일선(아래)으로
            continue
        name = cls.upper()
        doc.layers.add(name, color=_PAVE_ACI.get(cls, 8))
        polys = geom.geoms if geom.geom_type == "MultiPolygon" else [geom]
        for pg in polys:
            msp.add_lwpolyline(list(pg.exterior.coords), close=True).dxf.layer = name
            for interior in pg.interiors:
                msp.add_lwpolyline(list(interior.coords), close=True).dxf.layer = name
    for b in buildings:
        msp.add_lwpolyline(b["footprint_2d"], close=True).dxf.layer = "BUILDING"
        for hole in b.get("holes_2d", []):
            msp.add_lwpolyline(hole, close=True).dxf.layer = "BUILDING"
    for c in parcels:
        msp.add_lwpolyline(c["boundary_2d"], close=True).dxf.layer = "CADASTRE"
        if c.get("jibun"):
            poly = Polygon(c["boundary_2d"])
            if poly.is_empty:
                continue                       # 내부점 없음 — 라벨 생략(실질 미발생)
            rp = poly.representative_point()    # 오목·L자 필지도 내부 보장(정점 평균은 밖 가능)
            t = msp.add_text(str(c["jibun"]), height=1.5,
                             dxfattribs={"layer": "CADASTRE_LABEL"})
            t.set_placement((rp.x, rp.y))
    for c in contours:
        layer = "CONTOUR_MAJOR" if c["is_major"] else "CONTOUR_MINOR"
        pl = msp.add_lwpolyline(c["points"]); pl.dxf.layer = layer
        pl.dxf.elevation = c["level"]
    if road_centerlines:                     # 도로중심선 단일선(열린 폴리라인)
        doc.layers.add("ROAD_CENTERLINE", color=4)   # cyan ACI(자리표시 — 실무자 remap)
        for coords in road_centerlines:
            msp.add_lwpolyline(coords).dxf.layer = "ROAD_CENTERLINE"
    doc.saveas(p)
    return p
