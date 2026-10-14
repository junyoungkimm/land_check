import numpy as np
import trimesh
from shapely.geometry import Polygon
from terrain_engine.facemerge import _basis, _PLANAR_TOL, merge_submesh


def _curved_grid(n=30, amp=40.0, span=60.0, sigma=12.0):
    """부드러운 가우시안 돔(곡면) 삼각 그리드. trimesh.facets가 곡률 휴리스틱으로
    근사-coplanar 삼각형을 느슨히 묶지만, 그 묶음은 어떤 단일 평면에서도 크게 벗어난다."""
    x = np.linspace(0, span, n); y = np.linspace(0, span, n)
    Xg, Yg = np.meshgrid(x, y)
    Zg = amp * np.exp(-(((Xg - span / 2) / sigma) ** 2 + ((Yg - span / 2) / sigma) ** 2))
    verts = np.column_stack([Xg.ravel(), Yg.ravel(), Zg.ravel()])
    faces = []
    for r in range(n - 1):
        for c in range(n - 1):
            a = r * n + c; b = r * n + c + 1; d = (r + 1) * n + c; e = (r + 1) * n + c + 1
            faces.append([a, b, e]); faces.append([a, e, d])
    return trimesh.Trimesh(vertices=verts, faces=np.array(faces), process=False)


def _newell(pts):
    n = np.zeros(3); m = len(pts)
    for i in range(m):
        a, b = pts[i], pts[(i + 1) % m]
        n[0] += (a[1] - b[1]) * (a[2] + b[2])
        n[1] += (a[2] - b[2]) * (a[0] + b[0])
        n[2] += (a[0] - b[0]) * (a[1] + b[1])
    nn = np.linalg.norm(n)
    return n / nn if nn else n


def test_flat_quad_two_tris_merge_to_one():
    m = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
                        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    faces = merge_submesh(m)
    assert len(faces) == 1
    assert len(faces[0]["exterior"]) == 4
    assert np.allclose(np.abs(faces[0]["normal"]), [0, 0, 1], atol=1e-6)


def test_box_merges_to_six_faces_outward():
    m = trimesh.creation.box(extents=[2, 2, 2])     # 12 삼각형, 6 면
    faces = merge_submesh(m)
    assert len(faces) == 6
    for f in faces:
        assert len(f["exterior"]) == 4
        assert np.dot(_newell(f["exterior"]), f["normal"]) > 0.99


def test_winding_corrected_road_like():
    m = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]],
                        faces=[[0, 2, 1], [0, 3, 2]], process=False)  # CW
    faces = merge_submesh(m)
    assert len(faces) == 1
    assert np.dot(_newell(faces[0]["exterior"]), faces[0]["normal"]) > 0.99


def test_hole_preserved():
    ring = Polygon([(0, 0), (4, 0), (4, 4), (0, 4)],
                   [[(1, 1), (3, 1), (3, 3), (1, 3)]])
    v2, f = trimesh.creation.triangulate_polygon(ring, engine="earcut")
    v3 = np.column_stack([v2, np.zeros(len(v2))])
    m = trimesh.Trimesh(vertices=v3, faces=f, process=False)
    faces = merge_submesh(m)
    assert len(faces) == 1
    assert len(faces[0]["holes"]) == 1


def test_small_real_face_kept_not_min_area():
    s = 0.7
    m = trimesh.Trimesh(vertices=[[0, 0, 0], [s, 0, 0], [s, s, 0], [0, s, 0]],
                        faces=[[0, 1, 2], [0, 2, 3]], process=False)
    faces = merge_submesh(m)
    assert len(faces) == 1


def test_singleton_triangle_kept():
    m = trimesh.Trimesh(vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]],
                        faces=[[0, 1, 2]], process=False)
    faces = merge_submesh(m)
    assert len(faces) == 1 and len(faces[0]["exterior"]) == 3


def test_empty_mesh_returns_empty():
    m = trimesh.Trimesh(vertices=np.zeros((0, 3)), faces=np.zeros((0, 3), int), process=False)
    assert merge_submesh(m) == []


def test_curved_surface_not_flattened():
    """곡면(가우시안 돔)은 평탄화되면 안 된다 — 평면성 게이트가 곡면 facet 병합을 막아
    원본 삼각형을 그대로 유지(Z 왜곡 없음). 게이트 제거 시 이 테스트가 깨진다."""
    m = _curved_grid()
    mv = np.asarray(m.vertices)

    # 전제조건: trimesh.facets가 평면서 _PLANAR_TOL 이상 벗어나는 곡면 삼각형을
    # 실제로 묶는다(=게이트 없으면 평탄화됨). 이게 깨지면 테스트가 무의미 → 크게 실패.
    fn = m.facets_normal
    over_tol = 0
    for gi, fidx in enumerate(m.facets):
        _u, _v, n = _basis(fn[gi])
        origin = np.asarray(m.vertices[m.faces[fidx[0]][0]], float)
        verts = m.vertices[m.faces[fidx].ravel()]
        if np.abs((verts - origin) @ n).max() > _PLANAR_TOL:
            over_tol += 1
    assert over_tol > 0, "곡면 메쉬가 trimesh facets를 안 묶음 — 테스트가 게이트를 검증 못함"

    # 결과: 반환된 모든 면의 외곽 정점이 원본 메쉬 정점에서 _PLANAR_TOL 이내.
    # 곡면 facet이 공유 평면에 투영됐다면(평탄화) 표면에서 크게 벗어나 실패한다.
    faces = merge_submesh(m)
    worst = 0.0
    for f in faces:
        for p in f["exterior"]:
            worst = max(worst, float(np.linalg.norm(mv - np.asarray(p), axis=1).min()))
    assert worst < _PLANAR_TOL, f"곡면이 평탄화됨 — 정점이 표면서 {worst:.3f}m 벗어남"


def test_large_singleton_mesh_fast():
    """성능 회귀 가드: 단독삼각 루프에서 mesh.face_normals를 face마다 재접근하면
    trimesh 캐시 재해시(hash_fallback)가 face 수에 비례해 폭발 — 계림동 드레이프
    landcover(~70k face)서 merge_submesh 단독 163s 관측. 프로퍼티를 루프 전 1회
    numpy로 스냅샷하면 선형(~0.3s). 큰 all-singleton 메쉬가 넉넉한 시간 내 완료돼야."""
    import time
    n = 25000
    # 서로 떨어진 삼각형 n개 → 공유 엣지 없음 → facet 없음 → 전부 단독삼각 경로(루프 n회).
    base = (np.arange(n)[:, None] * np.array([[10.0, 0.0, 0.0]]))
    tri = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]])
    verts = (base[:, None, :] + tri[None, :, :]).reshape(-1, 3)
    faces = np.arange(n * 3).reshape(n, 3)
    m = trimesh.Trimesh(vertices=verts, faces=faces, process=False)
    t0 = time.perf_counter()
    out = merge_submesh(m)
    dt = time.perf_counter() - t0
    assert len(out) == n, f"단독삼각 {n}개가 보존돼야 (got {len(out)})"
    assert dt < 10.0, f"merge_submesh 느림 {dt:.1f}s — face_normals 루프 내 재접근 회귀"
