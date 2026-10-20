"""3ds 내보내기 테스트. trimesh 3ds 임포트 부재 → 자체 청크 파서로 왕복 검증."""
import struct

import numpy as np
import trimesh

from terrain_engine import export as export_mod


def _read_3ds(path):
    """최소 3DS 파서 → (objects, materials).
    objects: {name: {"nverts": int, "nfaces": int}}
    materials: {name: (r, g, b)}
    """
    buf = open(path, "rb").read()
    objects, materials = {}, {}

    def read_cstr(off):
        end = buf.index(b"\x00", off)
        return buf[off:end].decode("ascii"), end + 1

    def walk(start, end, ctx):
        i = start
        while i < end:
            cid, clen = struct.unpack_from("<HI", buf, i)
            bstart, bend = i + 6, i + clen
            if cid in (0x4D4D, 0x3D3D, 0x4100, 0xA020):   # 컨테이너 — 그대로 재귀
                walk(bstart, bend, ctx)
            elif cid == 0xAFFF:                            # MAT_ENTRY
                walk(bstart, bend, {"mat": None})
            elif cid == 0xA000:                            # MAT_NAME
                name, _ = read_cstr(bstart)
                ctx["mat"] = name
                materials.setdefault(name, None)
            elif cid == 0x0011:                            # COLOR_24
                r, g, b = struct.unpack_from("<3B", buf, bstart)
                if ctx.get("mat"):
                    materials[ctx["mat"]] = (r, g, b)
            elif cid == 0x4000:                            # NAMED_OBJECT
                name, p = read_cstr(bstart)
                objects[name] = {"nverts": 0, "nfaces": 0}
                walk(p, bend, {"name": name})
            elif cid == 0x4110:                            # VERTLIST
                (n,) = struct.unpack_from("<H", buf, bstart)
                objects[ctx["name"]]["nverts"] = n
            elif cid == 0x4120:                            # FACELIST
                (n,) = struct.unpack_from("<H", buf, bstart)
                objects[ctx["name"]]["nfaces"] = n
                walk(bstart + 2 + n * 8, bend, ctx)        # 면 뒤 MAT_GROUP 등
            i = bend

    walk(0, len(buf), {})
    return objects, materials


def test_read_3ds_parser_is_importable():
    """파서 자체 스모크 — 다음 Task의 라이터가 생성한 파일을 읽을 준비."""
    assert callable(_read_3ds)


def _quad_mesh(z=0.0, x0=0.0, y0=0.0, s=10.0):
    """2삼각형 quad Trimesh."""
    return trimesh.Trimesh(
        vertices=[[x0, y0, z], [x0 + s, y0, z], [x0 + s, y0 + s, z], [x0, y0 + s, z]],
        faces=[[0, 1, 2], [0, 2, 3]], process=False)


def test_3ds_plain_mode_terrain_and_building(tmp_path):
    """plain 모드(face_classes=None): TERRAIN+BUILDING 오브젝트, 재질 없음."""
    p = str(tmp_path / "t.3ds")
    mesh = _quad_mesh()
    buildings = [{"mesh": _quad_mesh(z=5.0), "assumed": False}]
    export_mod._export_3ds(mesh, buildings, p, face_classes=None, pavements=None)
    objects, materials = _read_3ds(p)
    assert set(objects) == {"TERRAIN", "BUILDING"}
    assert objects["TERRAIN"]["nverts"] == 4 and objects["TERRAIN"]["nfaces"] == 2
    assert objects["BUILDING"]["nfaces"] == 2
    assert materials == {}                       # plain 모드 — 재질 청크 없음


def test_3ds_pavement_material_color(tmp_path):
    """포장면(road) 그룹 → 명명 오브젝트 + landcover 색 재질."""
    from terrain_engine.landcover import CLASSES
    p = str(tmp_path / "t.3ds")
    mesh = _quad_mesh()
    pavements = [{"class": "road", "mesh": _quad_mesh(z=0.1)}]
    export_mod._export_3ds(mesh, [], p, face_classes=None, pavements=pavements)
    objects, materials = _read_3ds(p)
    assert "ROAD" in objects
    assert materials["ROAD"] == export_mod._hex_rgb(CLASSES["road"]["color"])


def test_3ds_flat_mode_colors_building_and_terrain(tmp_path):
    """flat_slabs(face_classes=None + pavements): 건물=웜화이트·바닥=ground색 재질.

    색은 '무엇이냐(건물·바닥)'로 정해져야 하므로 모양(flat/drape) 무관. 포장면이 있는
    flat 모드도 건물·바닥을 무색 회색으로 두지 않고 drape와 동일 색 규칙을 따른다.
    """
    from terrain_engine.landcover import CLASSES
    p = str(tmp_path / "t.3ds")
    mesh = _quad_mesh()
    buildings = [{"mesh": _quad_mesh(z=5.0), "assumed": False}]
    pavements = [{"class": "road", "mesh": _quad_mesh(z=0.1)}]
    export_mod._export_3ds(mesh, buildings, p, face_classes=None, pavements=pavements)
    _objects, materials = _read_3ds(p)
    assert materials["BUILDING"] == export_mod._hex_rgb(export_mod.BUILDING_COLOR)
    assert materials["TERRAIN"] == export_mod._hex_rgb(CLASSES["ground"]["color"])


def test_3ds_coordinates_are_meters(tmp_path):
    """좌표는 입력 미터 그대로(스케일 1.0) — skp 인치 스케일과 대비."""
    p = str(tmp_path / "t.3ds")
    mesh = _quad_mesh(s=25.0)
    export_mod._export_3ds(mesh, [], p)
    buf = open(p, "rb").read()
    # VERTLIST(0x4110) 첫 정점 x 읽어 25.0 범위 확인
    i = buf.index(struct.pack("<H", 0x4110))
    n = struct.unpack_from("<H", buf, i + 6)[0]
    verts = np.frombuffer(buf, dtype="<f4", count=n * 3, offset=i + 8).reshape(-1, 3)
    assert verts[:, 0].max() == 25.0            # 미터, 스케일 안 함


def test_3ds_splits_over_65535_faces(tmp_path):
    """면 > 65535 그룹은 서브 오브젝트로 분할, 총 면 수 보존·각 서브 ≤65535."""
    p = str(tmp_path / "big.3ds")
    n = 70000                                   # > 65535
    verts = np.random.rand(n * 3, 3).astype(float)
    faces = np.arange(n * 3).reshape(n, 3)
    big = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    export_mod._export_3ds(big, [], p, face_classes=None, pavements=None)
    objects, _ = _read_3ds(p)
    terrains = {k: v for k, v in objects.items() if k.startswith("TERRAIN")}
    assert len(terrains) >= 2                            # 분할됨
    assert sum(v["nfaces"] for v in terrains.values()) == n   # 면 보존
    for v in terrains.values():
        assert v["nverts"] <= 65535 and v["nfaces"] <= 65535


def test_export_mesh_files_emits_3ds(tmp_path):
    """formats에 '3ds' → terrain.3ds 생성·files['3ds'] 경로 반환."""
    import os
    mesh = _quad_mesh()
    files = export_mod.export_mesh_files(
        mesh, str(tmp_path), formats=("3ds",),
        buildings=[{"mesh": _quad_mesh(z=5.0), "assumed": False}])
    assert files["3ds"] == os.path.join(str(tmp_path), "terrain.3ds")
    assert os.path.getsize(files["3ds"]) > 0
    objects, _ = _read_3ds(files["3ds"])
    assert "TERRAIN" in objects and "BUILDING" in objects
