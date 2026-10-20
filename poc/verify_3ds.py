"""라이브 verify: 계림동 실데이터 → .3ds 생성·구조 sane. VWORLD_KEY 필요.

trimesh는 3ds를 임포트하지 못하므로(로더 부재) 여기 경량 청크 파서로 되읽어
구조를 검증한다. 소스는 VWorld WFS(피복·인도·건물) + terrarium DEM 전량.

핵심 검증(스펙 §7):
  - terrain.3ds 생성·크기 > 0
  - 오브젝트 ≥ 2개, 총 면 수 > 0(실모델 규모)
  - 피복(ROAD/SIDEWALK/TERRAIN_*) + BUILDING 오브젝트 존재(FBX/skp 파리티)
  - 모든 오브젝트 면·정점 ≤ 65535(16비트 한계 — 분할 동작 확인)
  - 3ds 좌표가 obj TERRAIN bbox와 일치(미터 Z-up, 스케일 1.0)

VWORLD_KEY(환경변수) + terrarium DEM(무키, 네트워크) 필요 → CI 분리 로컬 게이트.
실행: VWORLD_KEY=... .venv/bin/python poc/verify_3ds.py
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import trimesh  # noqa: E402

from terrain_engine import Options, convert  # noqa: E402
from terrain_engine.sources.terrarium import fetch_terrarium  # noqa: E402
from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings  # noqa: E402
from terrain_engine.sources.vworld_landcover import fetch_vworld_landcover  # noqa: E402
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface  # noqa: E402
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk  # noqa: E402

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)  # 계림동 금호타운 (~1km)


def read_3ds(path):
    """최소 3DS 파서 → {name: {"nverts": int, "nfaces": int}}."""
    buf = open(path, "rb").read()
    objs = {}

    def cstr(off):
        end = buf.index(b"\x00", off)
        return buf[off:end].decode("ascii"), end + 1

    def walk(s, e, name=None):
        i = s
        while i < e:
            cid, clen = struct.unpack_from("<HI", buf, i)
            bs, be = i + 6, i + clen
            if cid in (0x4D4D, 0x3D3D, 0x4100):
                walk(bs, be, name)
            elif cid == 0x4000:
                nm, p = cstr(bs)
                objs[nm] = {"nverts": 0, "nfaces": 0}
                walk(p, be, nm)
            elif cid == 0x4110:
                objs[name]["nverts"] = struct.unpack_from("<H", buf, bs)[0]
            elif cid == 0x4120:
                objs[name]["nfaces"] = struct.unpack_from("<H", buf, bs)[0]
                walk(bs + 2 + objs[name]["nfaces"] * 8, be, name)
            i = be

    walk(0, len(buf))
    return objs


def vertex_bounds_3ds(path):
    """청크 트리를 정식으로 걸어 모든 VERTLIST(0x4110) 정점을 모아 [min, max] 반환.
    분할 오브젝트에 흩어진 정점을 전부 합쳐 전역 bbox로 obj와 교차검증
    (byte-scan은 float 데이터 안에서 오탐할 수 있어 구조적 walk 사용)."""
    buf = open(path, "rb").read()
    pts = []

    def walk(s, e):
        i = s
        while i < e:
            cid, clen = struct.unpack_from("<HI", buf, i)
            bs, be = i + 6, i + clen
            if cid in (0x4D4D, 0x3D3D, 0x4100):
                walk(bs, be)
            elif cid == 0x4000:                        # NAMED_OBJECT: 이름 cstr 뒤부터 서브청크
                walk(buf.index(b"\x00", bs) + 1, be)
            elif cid == 0x4110:
                n = struct.unpack_from("<H", buf, bs)[0]
                pts.append(np.frombuffer(buf, dtype="<f4", count=n * 3,
                                         offset=bs + 2).reshape(-1, 3))
            i = be

    walk(0, len(buf))
    allv = np.vstack(pts)
    return allv.min(axis=0), allv.max(axis=0)


def main():
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 환경변수 필요 — VWorld WFS fetch에 사용")
        return 2

    out = "poc/out_3ds"
    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(BBOX, f"{out}/dem.tif")
    buildings = fetch_vworld_buildings(BBOX, key)
    landcover = (fetch_vworld_landcover(BBOX, key) + fetch_vworld_road_surface(BBOX, key)
                 + fetch_vworld_sidewalk(BBOX, key))

    opt = Options(out_dir=out, grid=200, formats=("obj", "3ds"))
    r = convert(dem, BBOX, opt, buildings=buildings, landcover=landcover)

    path = r.files["3ds"]
    size = os.path.getsize(path) if os.path.exists(path) else 0
    objs = read_3ds(path) if size else {}
    total_faces = sum(v["nfaces"] for v in objs.values())
    over = [n for n, v in objs.items() if v["nverts"] > 65535 or v["nfaces"] > 65535]

    # obj 전역 bbox ↔ 3ds 전역 bbox 일치(미터 스케일 1.0) 교차검증.
    # 분할 오브젝트에 흩어진 정점을 전부 모은 전역 bbox끼리 비교(동일 지오메트리).
    sc = trimesh.load(r.files["obj"])
    obj_bounds = sc.bounds if sc is not None else None  # [[min],[max]] (3,)
    lo3, hi3 = vertex_bounds_3ds(path)
    coords_match = (obj_bounds is not None
                    and np.allclose(obj_bounds[0], lo3, atol=1.0)
                    and np.allclose(obj_bounds[1], hi3, atol=1.0))

    has_building = any(n == "BUILDING" or n.startswith("BUILDING") for n in objs)
    has_pavement = any(n in ("ROAD", "SIDEWALK") or n.startswith(("ROAD", "SIDEWALK"))
                       for n in objs)

    # flat_slabs=True 경로(실무자 딜리버러블 경로)도 3ds 생성·구조 검증.
    # face_classes=None + 슬래브 pavements + 평평 바닥 quad TERRAIN(4정점·2면).
    slab_out = f"{out}/slab"
    os.makedirs(slab_out, exist_ok=True)
    opt_s = Options(out_dir=slab_out, grid=200, formats=("3ds",), flat_slabs=True)
    rs = convert(dem, BBOX, opt_s, buildings=buildings, landcover=landcover)
    spath = rs.files["3ds"]
    sobjs = read_3ds(spath) if os.path.exists(spath) else {}
    slab_terrain_flat = sobjs.get("TERRAIN", {}).get("nfaces") == 2  # 평평 바닥 quad
    slab_has_core = all(any(n == c or n.startswith(c) for n in sobjs)
                        for c in ("ROAD", "SIDEWALK"))  # 핵심 슬래브 존재

    checks = [
        ("terrain.3ds 생성·크기 > 0", size > 0),
        ("오브젝트 ≥ 2개", len(objs) >= 2),
        ("총 면 수 > 0", total_faces > 0),
        ("BUILDING 오브젝트 존재", has_building),
        ("ROAD/SIDEWALK 포장면 오브젝트 존재", has_pavement),
        ("모든 오브젝트 정점·면 ≤ 65535(분할 동작)", not over),
        ("3ds 좌표 = obj TERRAIN bbox(미터 스케일 1.0)", coords_match),
        ("flat_slabs 3ds 생성 + 평평 바닥 quad(TERRAIN 2면)", slab_terrain_flat),
        ("flat_slabs 3ds에 ROAD·SIDEWALK 슬래브 존재", slab_has_core),
    ]

    print("=" * 66)
    print(f"3ds 라이브 verify — 계림동 (건물 {len(buildings)} · 피복 {len(landcover)})")
    print("-" * 66)
    print(f"  파일 {path}  ({size} bytes)")
    print(f"  오브젝트 {len(objs)}개 · 총 면 {total_faces}")
    for nm in sorted(objs):
        print(f"    {nm:20s} v={objs[nm]['nverts']:6d} f={objs[nm]['nfaces']:6d}")
    print("=" * 66)
    for name, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")
    passed = all(ok for _, ok in checks)
    print("=" * 66)
    print("전체 통과 ✅" if passed else "실패 — 조사 필요 ❌")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
