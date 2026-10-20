"""절차적 재질 텍스처 PoC — FFT tileable 노이즈로 클래스별 타일 생성,

지형에 planar UV로 입혀 obj 저장 + 람베르트 음영 렌더. 스펙 §5 PoC 게이트.
엔진 미변경(poc 전용). 생성 알고리즘은 게이트 통과 후 terrain_engine/texture.py로 이관.
네트워크·VWORLD_KEY 필요(피복 취득).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
from PIL import Image

from terrain_engine.landcover import CLASSES

# 클래스별 텍스처 파라미터 — scale(얼룩 주파수, 작을수록 큰 얼룩), var(명도 대비 0..1)
_CLASS_SCALE = {"road": 3.0, "parking": 3.0, "water": 8.0,
                "green": 14.0, "forest": 20.0, "ground": 8.0}
_CLASS_VAR = {"road": 0.18, "parking": 0.20, "water": 0.30,
              "green": 0.45, "forest": 0.55, "ground": 0.35}
_CLASS_SEED = {"road": 11, "parking": 22, "water": 33,
               "green": 44, "forest": 55, "ground": 66}
_TILE_M = 6.0


def _hex_rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)


def _tileable_noise(size, scale, seed):
    """FFT 저역통과 백색잡음 → 부드럽고 순환 경계(자연 tileable) 노이즈 0..1."""
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((size, size))
    f = np.fft.fft2(white)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    freq = np.sqrt(fx ** 2 + fy ** 2)
    envelope = np.exp(-(freq * scale * size / 64.0) ** 2)  # 가우시안 저역통과
    smooth = np.real(np.fft.ifft2(f * envelope))
    smooth = (smooth - smooth.min()) / (np.ptp(smooth) + 1e-9)
    return smooth


def make_texture(cls, size=512):
    """클래스 → tileable PIL 텍스처(512²). 베이스색=CLASSES 색에서 명도 변조."""
    base = _hex_rgb(CLASSES[cls]["color"])
    n = _tileable_noise(size, _CLASS_SCALE[cls], _CLASS_SEED[cls])
    var = _CLASS_VAR[cls]
    factor = (1.0 - var / 2) + var * n            # 평균 ~1, ±var/2
    img = np.clip(base[None, None, :] * factor[:, :, None], 0, 255).astype("uint8")
    return Image.fromarray(img)


def planar_uv(vertices):
    """월드좌표 (x,y) → 타일 UV (6m 주기 반복)."""
    return np.column_stack([vertices[:, 0] / _TILE_M, vertices[:, 1] / _TILE_M])


def main():
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 필요")
        return 2
    import trimesh
    from terrain_engine import Options, convert
    from terrain_engine.landcover import classify_faces, split_by_class
    from terrain_engine.sources.terrarium import fetch_terrarium
    from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
    from terrain_engine.sources.vworld_cadastre import fetch_vworld_cadastre
    from terrain_engine.sources.vworld_landcover import (
        derive_landcover_from_cadastre, fetch_vworld_landcover)
    from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface

    bbox = (126.9790, 37.5770, 126.9900, 37.5860)   # 북촌+삼청공원 ~1km
    out = "poc/out_texture"
    os.makedirs(out, exist_ok=True)
    dem = fetch_terrarium(bbox, f"{out}/dem.tif")
    buildings = fetch_vworld_buildings(bbox, key)
    cadastre = fetch_vworld_cadastre(bbox, key)
    landcover = (fetch_vworld_landcover(bbox, key)
                 + fetch_vworld_road_surface(bbox, key)
                 + derive_landcover_from_cadastre(cadastre))
    # convert로 단색 obj를 만들되(피복 분류 재사용), 여기서는 mesh만 필요
    opt = Options(out_dir=out, grid=200, formats=("obj",))
    r = convert(dem, bbox, opt, buildings=buildings, cadastre=cadastre,
                landcover=landcover)

    # convert가 만든 단색 Scene을 로드해 지형 서브메쉬만 텍스처로 교체 렌더
    sc = trimesh.load(r.files["obj"])
    meshes = []
    for name, g in sc.geometry.items():
        if name.startswith("TERRAIN_"):
            cls = name.replace("TERRAIN_", "").lower()
            if cls in CLASSES:
                img = np.asarray(make_texture(cls)) / 255.0
                uv = planar_uv(g.vertices)
                meshes.append((g, uv, img, cls))
    _render(meshes, sc, f"{out}/texture_render.png")
    print(f"렌더 저장: {out}/texture_render.png (지형 텍스처 {len(meshes)}클래스)")
    return 0


def _render(meshes, scene, path):
    """UV로 타일 텍스처를 삼각형별 평균색 근사해 람베르트 음영 렌더(빠른 미리보기)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    light = np.array([0.4, 0.25, 0.88])
    light /= np.linalg.norm(light)
    fig = plt.figure(figsize=(11, 9))
    ax = fig.add_subplot(111, projection="3d")
    allv = []
    for g, uv, img, cls in meshes:
        tex_h, tex_w = img.shape[:2]
        tris = g.vertices[g.faces]
        allv.append(g.vertices)
        # 삼각형 중심 UV → 텍스처 픽셀색 샘플 (타일 wrap)
        cuv = uv[g.faces].mean(axis=1)
        px = (np.mod(cuv[:, 0], 1.0) * (tex_w - 1)).astype(int)
        py = (np.mod(cuv[:, 1], 1.0) * (tex_h - 1)).astype(int)
        cols = img[py, px]
        lam = 0.45 + 0.55 * np.clip(g.face_normals @ light, 0, 1)
        shaded = np.clip(cols * lam[:, None], 0, 1)
        ax.add_collection3d(Poly3DCollection(tris, facecolors=shaded,
                                             edgecolors="none"))
    for name, g in scene.geometry.items():
        if name == "BUILDING":
            tris = g.vertices[g.faces]
            lam = 0.45 + 0.55 * np.clip(g.face_normals @ light, 0, 1)
            base = np.array([0.92, 0.91, 0.89])
            ax.add_collection3d(Poly3DCollection(
                tris, facecolors=np.clip(base * lam[:, None], 0, 1),
                edgecolors="none"))
            allv.append(g.vertices)
    V = np.vstack(allv)
    ax.set_xlim(V[:, 0].min(), V[:, 0].max())
    ax.set_ylim(V[:, 1].min(), V[:, 1].max())
    ax.set_zlim(V[:, 2].min(), V[:, 2].min() + (np.ptp(V[:, 0])) * 0.35)
    ax.set_box_aspect((1, 1, 0.35))
    ax.view_init(elev=40, azim=-65)
    ax.set_axis_off()
    ax.set_title("procedural texture — Bukchon ~1km")
    plt.tight_layout()
    plt.savefig(path, dpi=130, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    sys.exit(main())
