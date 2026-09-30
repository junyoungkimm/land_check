"""평평 압출 슬래브 — 클린 2D 클래스 폴리곤을 각자 높이로 얇게 압출.

실무자 'line→폴리곤→압출' 워크플로 자동화. 드레이프/삼각분류 대신 클린 슬래브.
전 클래스 priority carve로 겹침 제거(인도<도로<주차<하천<녹지). 평평 전용.
"""
import trimesh
from shapely.geometry import box as _box
from shapely.ops import unary_union

from .landcover import CLASSES, prepare_ring_polygon
from .pavement import CURB_LIFT_M, clean_footprint

SLAB_BASE = 0.02                # 클래스 슬래브 바닥 z(바닥판 위, z파이팅 방지)
_HEIGHT = {"sidewalk": CURB_LIFT_M}   # 클래스별 추가 높이(연석). 그 외 0.


def build_slabs(class_rings, epsg, origin, clipbox, smooth_deg=0.0,
                thickness=0.1, ground_extent=None):
    """{cls: [ring(lon,lat), ...]} → [{"class","mesh"}] 평평 슬래브(+선택 바닥판).

    각 클래스 폴리곤을 SLAB_BASE(+연석)에서 thickness 두께로 압출. 전 클래스 priority carve.
    """
    class_polys = {}
    for cls, rings in class_rings.items():
        for r in rings:
            p, _ = prepare_ring_polygon(r, epsg, origin)
            if p is not None:
                class_polys.setdefault(cls, []).append(p)
    class_union = {c: unary_union(ps) for c, ps in class_polys.items()}

    results = []
    for cls, rings in class_rings.items():
        if cls not in CLASSES:
            continue
        winners = [u for c, u in class_union.items()
                   if CLASSES[c]["priority"] < CLASSES[cls]["priority"]]
        subtract = unary_union(winners) if winners else None
        base = SLAB_BASE + _HEIGHT.get(cls, 0.0)
        for r in rings:
            poly, _note = clean_footprint(r, epsg, origin, clipbox, 1.0,
                                          subtract, smooth_deg)
            if poly is None:
                continue
            try:
                mesh = trimesh.creation.extrude_polygon(poly, thickness)
            except Exception:
                continue
            mesh.apply_translation([0, 0, base])
            results.append({"class": cls, "mesh": mesh})
    if ground_extent is not None:
        gmesh = trimesh.creation.extrude_polygon(_box(*ground_extent), thickness)
        gmesh.apply_translation([0, 0, -thickness])
        results.append({"class": "ground", "mesh": gmesh})
    return results
