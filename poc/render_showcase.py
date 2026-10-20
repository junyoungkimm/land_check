"""랜딩 쇼케이스용 저작권-클린 렌더 생성 (영속 스크립트).

web/components/landing/OutputShowcase 가 쓰는 2종 웹 이미지를 생성한다. matplotlib
제목/범례/축(chrome) 없이 — 랜딩에 바로 올릴 깔끔한 산출물.

  web/public/showcase/model-3d.png   실터레인 기복 위 건물·도로·녹지 3D 오블리크(매싱)
  web/public/showcase/site-plan.png  클래스별 채색 평면도(colorplan 색면) = 정밀 증거

저작권: 3D 모델은 이 스크립트가 직접 VWorld(건물·지적·피복·인도) + terrarium 개방 DEM
으로 fetch→convert 하므로 소스가 VWorld/개방데이터로 확정(폐기한 NGII 전무). 평면도는
poc/deliverable.py 가 동일 bbox·동일 소스로 만든 out_gyerim_v4/terrain_colorplan.dxf 재사용.

실행: VWORLD_KEY=... .venv/bin/python poc/render_showcase.py
      (obj 캐시 있으면 재fetch 생략 — 렌더 튜닝 반복용. 강제 재생성은 --refetch)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import matplotlib
matplotlib.use("Agg")
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from terrain_engine.export import BUILDING_COLOR
from terrain_engine.landcover import CLASSES

BBOX = (126.9155, 35.1589, 126.9265, 35.1679)   # 계림동 금호타운 (deliverable.py와 동일)
OUT = "poc/out_showcase"
WEB = "web/public/showcase"
PLAN_DXF = "poc/out_gyerim_v4/terrain_colorplan.dxf"   # 동일 bbox·동일 VWorld 소스(채색 면)

CLS_COLOR = {
    "ROAD": CLASSES["road"]["color"],
    "SIDEWALK": CLASSES["sidewalk"]["color"],
    "PARKING": CLASSES["parking"]["color"],
    "GREEN": CLASSES["green"]["color"],
    "WATER": CLASSES["water"]["color"],
    "TERRAIN": CLASSES["ground"]["color"],
}


def _geom_color(name):
    if name.startswith("BUILDING"):
        return BUILDING_COLOR
    return CLS_COLOR.get(name, "#cccccc")


def _shade(tris, base_hex, ambient=0.6, diffuse=0.4, lightdir=(0.4, 0.5, 0.78)):
    """면 법선·광원 램버트 셰이딩 → 면별 RGB. 지형 기복·건물 입체가 읽히게.
    ambient 낮추면 그림자(벽면)가 짙어져 매싱 입체가 또렷해진다."""
    base = np.array(mcolors.to_rgb(base_hex))
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, ln, out=np.zeros_like(n), where=ln > 0)
    L = np.array(lightdir) / np.linalg.norm(lightdir)
    lam = np.clip(np.abs(n @ L), 0, 1)
    return base[None, :] * (ambient + diffuse * lam)[:, None]


def _autocrop(path, bg=None, pad=14):
    """빈 여백 제거 — 투명(bg=None)은 알파 bbox, 단색은 그 색과의 차 bbox 기준."""
    from PIL import Image, ImageChops
    im = Image.open(path).convert("RGBA")
    if bg is None:
        bbox = im.split()[-1].getbbox()
    else:
        diff = ImageChops.difference(im.convert("RGB"),
                                     Image.new("RGB", im.size, bg))
        bbox = diff.getbbox()
    if bbox:
        l, t, r, b = bbox
        im = im.crop((max(0, l - pad), max(0, t - pad),
                      min(im.width, r + pad), min(im.height, b + pad)))
        im.save(path)


def _set_equal_3d(ax, v, z_pad=0.55, z_aspect=0.42):
    xmin, ymin, zmin = v.min(0)
    xmax, ymax, zmax = v.max(0)
    xr, yr = xmax - xmin, ymax - ymin
    r = max(xr, yr) / 2
    cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
    ax.set_xlim(cx - r, cx + r)
    ax.set_ylim(cy - r, cy + r)
    ax.set_zlim(zmin, zmin + max(zmax - zmin, r * z_pad))
    ax.set_box_aspect((1, 1, z_aspect))


def fetch_and_convert():
    """VWorld+terrarium → 실터레인 obj (저작권 소스 확정). 캐시되면 생략."""
    obj = f"{OUT}/terrain.obj"
    if os.path.exists(obj) and "--refetch" not in sys.argv:
        print(f"캐시 사용: {obj} (강제 재생성 --refetch)")
        return obj
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 환경변수 필요 — VWorld fetch에 사용")
        sys.exit(2)

    from terrain_engine import Options, convert
    from terrain_engine.sources.terrarium import fetch_terrarium
    from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
    from terrain_engine.sources.vworld_cadastre import fetch_vworld_cadastre
    from terrain_engine.sources.vworld_landcover import (
        derive_landcover_from_cadastre, fetch_vworld_landcover)
    from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface
    from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk

    print(f"계림동 소스 fetch 중… bbox={BBOX}")
    bld = fetch_vworld_buildings(BBOX, key)
    cad = fetch_vworld_cadastre(BBOX, key)
    lc = fetch_vworld_landcover(BBOX, key) + fetch_vworld_road_surface(BBOX, key)
    der = derive_landcover_from_cadastre(cad)
    sw = fetch_vworld_sidewalk(BBOX, key)
    print(f"  건물 {len(bld)} · 지적 {len(cad)} · 피복 {len(lc)}+{len(der)} · 인도 {len(sw)}")

    os.makedirs(OUT, exist_ok=True)
    dem = fetch_terrarium(BBOX, f"{OUT}/dem.tif")
    # 실터레인(flat_slabs=False) — 지형 기복이 보여야 쇼케이스로 설득력. obj만 필요.
    opt = Options(out_dir=OUT, grid=200, formats=("obj",), flat_slabs=False)
    print("convert(flat_slabs=False) …")
    r = convert(dem, BBOX, opt, buildings=bld, cadastre=cad, landcover=lc + der + sw)
    print(f"  슬래브 {r.n_pavement_polys} · 건물 {r.n_buildings} · 바닥정점 {r.n_points}")
    return obj


def render_model_3d(obj_path, out_png, elev=27, azim=-57):
    sc = trimesh.load(obj_path)
    geoms = sc.geometry if isinstance(sc, trimesh.Scene) else {"MESH": sc}
    fig = plt.figure(figsize=(14, 10))
    ax = fig.add_subplot(111, projection="3d")
    for name, g in geoms.items():
        tris = g.vertices[g.faces]
        if name.startswith("BUILDING"):
            fc = _shade(tris, _geom_color(name), ambient=0.42, diffuse=0.58)
        else:
            fc = _shade(tris, _geom_color(name), ambient=0.62, diffuse=0.38)
        ax.add_collection3d(Poly3DCollection(tris, facecolors=fc,
                                             edgecolor="none", linewidths=0))
    allv = np.vstack([g.vertices for g in geoms.values()])
    _set_equal_3d(ax, allv)
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    fig.savefig(out_png, dpi=140, bbox_inches="tight", transparent=True,
                pad_inches=0.0)
    plt.close(fig)
    _autocrop(out_png)
    print(f"  {out_png}")


def render_plan_cad(dxf_path, out_png):
    import ezdxf
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    doc = ezdxf.readfile(dxf_path)
    fig = plt.figure(figsize=(14, 14))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    ctx = RenderContext(doc)
    Frontend(ctx, MatplotlibBackend(ax)).draw_layout(doc.modelspace(), finalize=True)
    fig.savefig(out_png, dpi=130, bbox_inches="tight", facecolor="white",
                pad_inches=0.1)
    plt.close(fig)
    _autocrop(out_png, bg=(255, 255, 255))
    print(f"  {out_png}")


def main():
    plt.rcParams["font.family"] = ["AppleGothic", "sans-serif"]
    plt.rcParams["axes.unicode_minus"] = False
    os.makedirs(WEB, exist_ok=True)

    obj = fetch_and_convert()
    print(f"렌더 → {WEB}/")
    render_model_3d(obj, f"{WEB}/model-3d.png")
    if os.path.exists(PLAN_DXF):
        render_plan_cad(PLAN_DXF, f"{WEB}/site-plan.png")
    else:
        print(f"  ⚠️ {PLAN_DXF} 없음 — 평면도 스킵 (poc/deliverable.py 먼저 실행)")
    print("완료.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
