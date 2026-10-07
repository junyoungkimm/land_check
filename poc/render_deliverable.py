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


def render_topdown():
    """3D 모델 탑다운(위에서 내려본 평면) — 슬래브·건물 풋프린트 한눈에."""
    sc = trimesh.load(f"{D}/terrain.obj")
    geoms = sc.geometry if isinstance(sc, trimesh.Scene) else {"MESH": sc}
    fig = plt.figure(figsize=(13, 13))
    ax = fig.add_subplot(111, projection="3d")
    for name, g in geoms.items():
        tris = g.vertices[g.faces]
        col = _geom_color(name)
        if name.startswith("BUILDING"):
            pc = Poly3DCollection(tris, facecolors=_shade(tris, col),
                                  edgecolor="none", linewidths=0)
        else:
            pc = Poly3DCollection(tris, facecolor=col, edgecolor="none",
                                  linewidths=0)
        ax.add_collection3d(pc)
    allv = np.vstack([g.vertices for g in geoms.values()])
    _set_equal_3d(ax, allv)
    ax.view_init(elev=89, azim=-90)
    ax.set_axis_off()
    _legend(fig)
    fig.suptitle("④ 3D 모델 탑다운 — 슬래브·건물 풋프린트 (위에서)", fontsize=15)
    fig.savefig(f"{D}/png/04_topdown.png", dpi=115, bbox_inches="tight")
    plt.close(fig)
    print("  04_topdown.png")


def render_curb_section():
    """연석 단면 — 인도가 도로보다 +140mm 높은 것(실무자 #1 관심)을 z 실측으로 표시."""
    sc = trimesh.load(f"{D}/terrain.obj")
    geoms = sc.geometry if isinstance(sc, trimesh.Scene) else {"MESH": sc}
    ground = {n: g for n, g in geoms.items() if not n.startswith("BUILDING")}
    # 인도 정점이 가장 조밀한 y밴드 선택 → 그 x구간 확대
    swv = ground.get("SIDEWALK")
    if swv is None:
        print("  (SIDEWALK 없음 — 단면 스킵)")
        return
    sy = swv.vertices[:, 1]
    y0 = float(np.median(sy))
    band = 3.0
    fig, ax = plt.subplots(figsize=(15, 5))
    xs_sw = []
    for name, g in ground.items():
        v = g.vertices
        m = np.abs(v[:, 1] - y0) < band
        if not m.any():
            continue
        x, z = v[m, 0], v[m, 2]
        ax.scatter(x, z, s=6, color=_geom_color(name),
                   label={"ROAD": "도로", "SIDEWALK": "인도", "PARKING": "주차",
                          "GREEN": "녹지", "WATER": "하천",
                          "TERRAIN": "바닥"}.get(name, name), zorder=3)
        if name == "SIDEWALK":
            xs_sw = x
    if len(xs_sw):
        cx = float(np.median(xs_sw))
        ax.set_xlim(cx - 40, cx + 40)
    ax.set_ylim(-0.1, 0.45)
    ax.axhline(0.02, color="#4a4a4a", ls="--", lw=0.8, alpha=0.6)
    ax.axhline(0.16, color="#b5b1a8", ls="--", lw=0.8, alpha=0.9)
    ax.annotate("", xy=(ax.get_xlim()[0] + 5, 0.16), xytext=(ax.get_xlim()[0] + 5, 0.02),
                arrowprops=dict(arrowstyle="<->", color="red"))
    ax.text(ax.get_xlim()[0] + 6, 0.09, "연석 140mm", color="red", fontsize=12,
            va="center")
    ax.set_xlabel("x (m)")
    ax.set_ylabel("z (m, 실측)")
    ax.set_title("⑤ 연석 단면 — 도로(z≈0.02) vs 인도(z≈0.16), +140mm 분리 (겹침 carve)",
                 fontsize=14)
    ax.legend(loc="upper right", fontsize=10, ncol=6)
    ax.grid(True, alpha=0.25)
    fig.savefig(f"{D}/png/05_curb_section.png", dpi=120, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    print("  05_curb_section.png")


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
    import argparse
    global D
    ap = argparse.ArgumentParser(description="딜리버러블 미리보기 PNG 렌더 (다지역)")
    ap.add_argument("--dir", default=D, help=f"딜리버러블 디렉토리 (기본 {D})")
    D = ap.parse_args().dir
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
    render_topdown()
    render_curb_section()
    print("완료.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
