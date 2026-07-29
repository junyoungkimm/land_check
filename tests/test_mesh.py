import numpy as np
from terrain_engine.mesh import build_mesh


def _flat_grid(n=10, w=1400.0, h=1100.0):
    x = np.linspace(0, w, n)
    y = np.linspace(0, h, n)
    Xg, Yg = np.meshgrid(x, y)
    Z = 50.0 + 0.1 * Xg + 0.05 * Yg  # 기울어진 평면
    return Xg.ravel(), Yg.ravel(), Z.ravel()


def test_build_mesh_counts_and_z_passthrough():
    x, y, z = _flat_grid()
    m = build_mesh(x, y, z)
    assert len(m.vertices) == 100
    assert len(m.faces) > 0
    # 고도값이 그대로 z축에 실림 (정점 순서 보존: process=False)
    np.testing.assert_allclose(m.vertices[:, 2], z)


def test_build_mesh_covers_full_extent():
    """딜로니는 볼록껍질(=직사각형 격자 전체)을 빈틈없이 덮는다 — 2D 투영 면적 검증."""
    x, y, z = _flat_grid()
    m = build_mesh(x, y, z)
    v2 = m.vertices[:, :2]
    tri = v2[m.faces]  # (n_faces, 3, 2)
    d1, d2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]
    area2 = np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / 2.0
    np.testing.assert_allclose(area2.sum(), 1400.0 * 1100.0, rtol=1e-9)
