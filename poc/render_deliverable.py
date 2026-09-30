"""딜리버러블 미리보기 PNG 렌더 — poc/out_gyerim_v4 → png/.

실무자 전달 전 사용자가 먼저 눈으로 확인하는 용도(비계약). matplotlib 오프스크린.
  01_3d.png        3D 오블리크 2뷰 (flat_slabs 클린 슬래브 + 건물, 클래스 채색)
  02_colorplan.png 2D 채색 평면 (colorplan_dxf SOLID HATCH 색면)
  03_siteplan.png  2D 라인 도면 (siteplan_dxf 클린 벡터 + 지번)

주의: 3D는 z를 실제스케일로 그림(평탄화라 대지 평평·건물만 높이). png는 gitignore.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import trimesh
from matplotlib.patches import Patch
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from terrain_engine.export import BUILDING_COLOR
from terrain_engine.landcover import CLASSES

D = "poc/out_gyerim_v4"

# 3D 지오메트리 이름 → 색 (obj Scene 키)
CLS_COLOR = {
    "ROAD": CLASSES["road"]["color"],
    "SIDEWALK": CLASSES["sidewalk"]["color"],
    "PARKING": CLASSES["parking"]["color"],
    "GREEN": CLASSES["green"]["color"],
    "WATER": CLASSES["water"]["color"],
    "TERRAIN": CLASSES["ground"]["color"],
}
LEGEND = [("도로", CLASSES["road"]["color"]), ("인도", CLASSES["sidewalk"]["color"]),
          ("주차", CLASSES["parking"]["color"]), ("녹지", CLASSES["green"]["color"]),
          ("하천", CLASSES["water"]["color"]), ("건물", BUILDING_COLOR)]


def _geom_color(name):
    if name.startswith("BUILDING"):
        return BUILDING_COLOR
    return CLS_COLOR.get(name, "#cccccc")


def _shade(tris, base_hex, lightdir=(0.4, 0.5, 0.75)):
    """면 법선·광원으로 램버트 셰이딩 → 면별 RGB (건물이 입체로 읽히게)."""
    import matplotlib.colors as mcolors
    base = np.array(mcolors.to_rgb(base_hex))
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(n, axis=1, keepdims=True)
    n = np.divide(n, ln, out=np.zeros_like(n), where=ln > 0)
    L = np.array(lightdir) / np.linalg.norm(lightdir)
    lam = np.clip(np.abs(n @ L), 0, 1)            # |cos| — 위/옆 모두 밝기 부여
    bright = 0.55 + 0.45 * lam                     # 0.55~1.0
    return base[None, :] * bright[:, None]


def render_3d():
    sc = trimesh.load(f"{D}/terrain.obj")
    geoms = sc.geometry if isinstance(sc, trimesh.Scene) else {"MESH": sc}
    fig = plt.figure(figsize=(20, 9))
    fig.suptitle("① 3D 모델 (OBJ/FBX/SKP) — flat_slabs 클린 슬래브·평탄화·연석140mm·실제스케일",
                 fontsize=15)
    for i, (elev, azim, title) in enumerate(
            [(24, -60, "오블리크 1"), (28, 120, "오블리크 2")]):
        ax = fig.add_subplot(1, 2, i + 1, projection="3d")
        for name, g in geoms.items():
            tris = g.vertices[g.faces]
            col = _geom_color(name)
            if name.startswith("BUILDING"):
                fc = _shade(tris, col)             # 램버트 셰이딩(입체감)
                pc = Poly3DCollection(tris, facecolors=fc, edgecolor="none",
                                      linewidths=0)
            else:
                pc = Poly3DCollection(tris, facecolor=col, edgecolor="none",
                                      linewidths=0)
            ax.add_collection3d(pc)
        allv = np.vstack([g.vertices for g in geoms.values()])
        _set_equal_3d(ax, allv)
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
        ax.set_title(title, fontsize=12)
    _legend(fig)
    fig.savefig(f"{D}/png/01_3d.png", dpi=110, bbox_inches="tight")
    plt.close(fig)
    print("  01_3d.png")


def _set_equal_3d(ax, v):
    xmin, ymin, zmin = v.min(0)
    xmax, ymax, zmax = v.max(0)
    xr, yr = xmax - xmin, ymax - ymin
    r = max(xr, yr) / 2
    cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
    ax.set_xlim(cx - r, cx + r)
    ax.set_ylim(cy - r, cy + r)
    ax.set_zlim(zmin, zmin + max(zmax - zmin, r * 0.6))
    ax.set_box_aspect((1, 1, 0.35))


def _legend(fig):
    handles = [Patch(facecolor=c, edgecolor="#888", label=n) for n, c in LEGEND]
    fig.legend(handles=handles, loc="lower center", ncol=len(LEGEND),
               frameon=False, fontsize=11, bbox_to_anchor=(0.5, 0.0))


def render_dxf(dxf_name, out_name, title):
    import ezdxf
    from ezdxf.addons.drawing import Frontend, RenderContext
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    doc = ezdxf.readfile(f"{D}/{dxf_name}")
    fig = plt.figure(figsize=(14, 14))
    ax = fig.add_axes([0, 0, 1, 1])
    ctx = RenderContext(doc)
    out = MatplotlibBackend(ax)
    Frontend(ctx, out).draw_layout(doc.modelspace(), finalize=True)
    ax.set_title(title, fontsize=15, pad=12)
    fig.savefig(f"{D}/png/{out_name}", dpi=120, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    print(f"  {out_name}")


def main():
    if not os.path.exists(f"{D}/terrain.obj"):
        print(f"{D}/terrain.obj 없음 — 먼저 poc/deliverable.py 실행")
        return 2
    os.makedirs(f"{D}/png", exist_ok=True)
    plt.rcParams["font.family"] = ["AppleGothic", "sans-serif"]
    plt.rcParams["axes.unicode_minus"] = False
    print(f"렌더 → {D}/png/")
    render_3d()
    render_dxf("terrain_colorplan.dxf", "02_colorplan.png",
               "② 2D 채색 평면 (colorplan_dxf) — 클래스별 색면·클린 경계·삼각형 없음")
    render_dxf("terrain_siteplan.dxf", "03_siteplan.png",
               "③ 2D 라인 도면 (siteplan_dxf) — 클린 벡터 경계 + 지번")
    print("완료.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
