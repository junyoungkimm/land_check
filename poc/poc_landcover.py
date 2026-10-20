"""피복(land cover) 설계 검증 PoC — 지형 메쉬 면 분류 방식 실증.

북촌 확대 영역: 도로(실측 도로경계면 lt_c_n3a0010000)·주차장(UPISUQ152)·공원(153) + 지적 지목(임야/하천→forest/water)
→ ~5m 그리드 지형 → 삼각형 중심점 분류 → 채색 렌더 PNG + 클래스 통계.
API키: 환경변수 VWORLD_KEY. 네트워크 필요(CI와 분리). 출력: poc/out_landcover/.
"""
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from shapely.geometry import Point, Polygon, MultiPolygon
from shapely.strtree import STRtree

from terrain_engine.source import load_dem
from terrain_engine.project import pick_belt, project_to_local, project_xy
from terrain_engine.mesh import build_mesh
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface

KEY = os.environ.get("VWORLD_KEY")
BBOX = (126.9790, 37.5770, 126.9900, 37.5860)  # 북촌+삼청공원 자락 (~970m x 1000m)
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out_landcover")

COLORS = {"road": "#4a4a4a", "parking": "#8a8a8a", "green": "#66bb6a",
          "forest": "#2e7d32", "water": "#42a5f5", "ground": "#bdbab2"}
PRIORITY = ["road", "parking", "water", "green", "forest"]  # 앞이 이김


def fetch_layer(data, bbox, max_pages=20):
    lon_min, lat_min, lon_max, lat_max = bbox
    feats = []
    for page in range(1, max_pages + 1):
        params = {"service": "data", "version": "2.0", "request": "GetFeature",
                  "format": "json", "data": data,
                  "geomFilter": f"BOX({lon_min},{lat_min},{lon_max},{lat_max})",
                  "crs": "EPSG:4326", "size": "1000", "page": str(page),
                  "key": KEY, "domain": "localhost"}
        url = "https://api.vworld.kr/req/data?" + urllib.parse.urlencode(params)
        js = json.loads(urllib.request.urlopen(url, timeout=60).read())
        if js["response"]["status"] != "OK":
            break
        fs = js["response"]["result"]["featureCollection"]["features"]
        feats.extend(fs)
        if len(fs) < 1000:
            break
    return feats


def rings_of(geom):
    if geom.get("type") == "Polygon":
        return [geom["coordinates"][0]]
    if geom.get("type") == "MultiPolygon":
        return [poly[0] for poly in geom["coordinates"]]
    return []


def main():
    if not KEY:
        print("VWORLD_KEY 환경변수 필요 — 예: VWORLD_KEY=<키> python3 poc/poc_landcover.py")
        return 2
    os.makedirs(OUT, exist_ok=True)
    # 1) 데이터 취득
    dem = fetch_terrarium(BBOX, f"{OUT}/lc_dem.tif")
    layers = {}
    for cls, code in [("parking", "LT_C_UPISUQ152"), ("green", "LT_C_UPISUQ153")]:
        feats = fetch_layer(code, BBOX)
        layers[cls] = [r for f in feats for r in rings_of(f["geometry"])]
        print(f"{cls}: features={len(feats)} rings={len(layers[cls])}")
    # 도로 면은 수치지형도 실측 도로경계면(lt_c_n3a0010000)에서 — 파이프라인과 동일(UPISUQ151 폐기)
    layers["road"] = [r for it in fetch_vworld_road_surface(BBOX, KEY) for r in it["rings"]]
    print(f"road: rings={len(layers['road'])}")

    # 지적 지목 → forest/water (지목은 jibun 끝 글자)
    cad = fetch_layer("LP_PA_CBND_BUBUN", BBOX)
    jimok_map = {"임": "forest", "천": "water", "구": "water", "유": "water"}
    n_jimok = {}
    for f in cad:
        jibun = (f.get("properties", {}).get("jibun") or "")
        cls = jimok_map.get(jibun[-1:]) if jibun else None
        if cls:
            n_jimok[cls] = n_jimok.get(cls, 0) + 1
            layers.setdefault(cls, []).extend(rings_of(f["geometry"]))
    print(f"지적 {len(cad)}필지 중 지목 파생: {n_jimok}")

    # 2) 지형 ~5m 그리드 (bbox ~1km → grid 200 = ~5m)
    LO, LA, Z, warns = load_dem(dem, BBOX, grid=200)
    epsg, _, _ = pick_belt((BBOX[0] + BBOX[2]) / 2)
    Xl, Yl, origin = project_to_local(LO.ravel(), LA.ravel(), epsg)
    mesh = build_mesh(Xl, Yl, Z.ravel())
    print(f"지형: {len(mesh.faces)} tri, grid 200 (~{(Xl.max()-Xl.min())/199:.1f}m)")

    # 3) 피복 폴리곤을 같은 로컬 프레임으로 투영 + STRtree 분류
    polys, poly_cls = [], []
    for cls in PRIORITY:
        for ring in layers.get(cls, []):
            lons = [p[0] for p in ring]
            lats = [p[1] for p in ring]
            px, py = project_xy(lons, lats, epsg, origin)
            poly = Polygon(zip(px, py))
            if not poly.is_valid:
                poly = poly.buffer(0)
            if poly.is_empty:
                continue
            polys.append(poly)
            poly_cls.append(cls)
    tree = STRtree(polys)
    prio = {c: i for i, c in enumerate(PRIORITY)}

    cent = mesh.triangles_center  # (n,3)
    face_cls = np.full(len(mesh.faces), "ground", dtype=object)
    for i, (cx, cy, _) in enumerate(cent):
        pt = Point(cx, cy)
        best = None
        for j in tree.query(pt):
            if polys[j].contains(pt):
                c = poly_cls[j]
                if best is None or prio[c] < prio[best]:
                    best = c
        if best:
            face_cls[i] = best

    total = len(face_cls)
    print("\n클래스별 삼각형 (전체 %d):" % total)
    for c in list(PRIORITY) + ["ground"]:
        n = int((face_cls == c).sum())
        print(f"  {c:8s}: {n:6d} ({100*n/total:.1f}%)")

    # 4) 국가건물 압출 (실측 층수) — 같은 프레임
    from terrain_engine.building import extrude_buildings
    from terrain_engine.drape import make_elevation_fn
    from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings

    blds = fetch_vworld_buildings(BBOX, KEY)
    elev_fn = make_elevation_fn(BBOX, Z)
    parts, _ = extrude_buildings(blds, epsg, origin, elev_fn,
                                 floor_height=3.3, default_levels=2)
    print(f"건물: {len(blds)}동 취득 → {len(parts)}파트 압출")

    # 5) OBJ+MTL 색 내보내기 검증 — 클래스별 서브메쉬 + 건물
    import trimesh
    scene = trimesh.Scene()
    for c in list(PRIORITY) + ["ground"]:
        idx = np.where(face_cls == c)[0]
        if not len(idx):
            continue
        sub = mesh.submesh([idx], append=True)
        rgb = tuple(int(COLORS[c][i:i+2], 16) for i in (1, 3, 5)) + (255,)
        sub.visual = trimesh.visual.TextureVisuals(
            material=trimesh.visual.material.SimpleMaterial(
                name=f"TERRAIN_{c.upper()}", diffuse=rgb))
        scene.add_geometry(sub, node_name=f"TERRAIN_{c.upper()}")
    bmesh = trimesh.util.concatenate([p["mesh"] for p in parts])
    bmesh.visual = trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.SimpleMaterial(
            name="BUILDING", diffuse=(235, 235, 228, 255)))
    scene.add_geometry(bmesh, node_name="BUILDING")
    obj_path = f"{OUT}/landcover_city.obj"
    scene.export(obj_path)
    has_mtl = os.path.exists(f"{OUT}/material.mtl") or "mtllib" in open(obj_path).read(2000)
    re_scene = trimesh.load(obj_path)
    print(f"OBJ 내보내기: {obj_path} (mtllib={has_mtl}, 재로드 {len(re_scene.geometry)}지오메트리)")

    # 6) 렌더 — 지형 피복 + 건물 결합
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    tris = mesh.vertices[mesh.faces]
    fcolors = [COLORS[c] for c in face_cls]
    btris = bmesh.vertices[bmesh.faces]

    # 람베르트 음영 — 실제 3D 뷰어에서 보이는 것과 유사하게
    def shade(m, base_rgb):
        n = m.face_normals
        light = np.array([0.4, 0.25, 0.88]); light /= np.linalg.norm(light)
        lam = 0.45 + 0.55 * np.clip(n @ light, 0, 1)
        base = np.asarray(base_rgb, dtype=float)
        if base.ndim == 1:
            base = np.tile(base, (len(n), 1))
        return np.clip(base * lam[:, None], 0, 1)

    hex2rgb = lambda h: np.array([int(h[i:i+2], 16) / 255 for i in (1, 3, 5)])
    t_base = np.array([hex2rgb(COLORS[c]) for c in face_cls])
    t_shaded = shade(mesh, t_base)
    b_shaded = shade(bmesh, hex2rgb("#f2ede1"))

    def draw(ax, sel_t, sel_b, elev, azim, zscale=1.0):
        ax.add_collection3d(Poly3DCollection(
            mesh.vertices[mesh.faces[sel_t]], facecolors=t_shaded[sel_t],
            edgecolors="none"))
        ax.add_collection3d(Poly3DCollection(
            bmesh.vertices[bmesh.faces[sel_b]], facecolors=b_shaded[sel_b],
            edgecolors="none"))

    fig = plt.figure(figsize=(17, 8))
    # 전체 사선 뷰
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    all_t = np.arange(len(mesh.faces)); all_b = np.arange(len(bmesh.faces))
    draw(ax, all_t, all_b, 40, -65)
    ax.set_xlim(Xl.min(), Xl.max()); ax.set_ylim(Yl.min(), Yl.max())
    ax.set_zlim(Z.min(), Z.min() + (Xl.max() - Xl.min()) * 0.35)
    ax.set_box_aspect((1, 1, 0.35)); ax.view_init(elev=40, azim=-65)
    ax.set_axis_off(); ax.set_title("full area — shaded")

    # 클로즈업 (중앙 350m)
    cx0, cy0 = (Xl.min() + Xl.max()) / 2, (Yl.min() + Yl.max()) / 2
    R = 175
    tc = mesh.triangles_center; bc = bmesh.triangles_center
    sel_t = np.where((np.abs(tc[:, 0] - cx0) < R) & (np.abs(tc[:, 1] - cy0) < R))[0]
    sel_b = np.where((np.abs(bc[:, 0] - cx0) < R) & (np.abs(bc[:, 1] - cy0) < R))[0]
    ax = fig.add_subplot(1, 2, 2, projection="3d")
    draw(ax, sel_t, sel_b, 35, -55)
    zmin = tc[sel_t][:, 2].min()
    ax.set_xlim(cx0 - R, cx0 + R); ax.set_ylim(cy0 - R, cy0 + R)
    ax.set_zlim(zmin, zmin + 2 * R * 0.45)
    ax.set_box_aspect((1, 1, 0.45)); ax.view_init(elev=35, azim=-55)
    ax.set_axis_off(); ax.set_title("close-up 350m — shaded")

    plt.tight_layout()
    path = f"{OUT}/landcover_shaded.png"
    plt.savefig(path, dpi=130, bbox_inches="tight", facecolor="white")
    print(f"\n렌더 저장: {path}")


if __name__ == "__main__":
    sys.exit(main())
