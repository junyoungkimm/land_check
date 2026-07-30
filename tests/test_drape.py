import numpy as np
from terrain_engine.drape import make_elevation_fn

BBOX = (126.980, 37.545, 126.996, 37.556)


def _ramp_Z(g=10):
    # 남(행0)→북 고도 40→80 선형 (row 0 = lat_min 규약)
    return np.tile(np.linspace(40.0, 80.0, g)[:, None], (1, g))


def test_elevation_at_grid_nodes():
    Z = _ramp_Z(10)
    elev = make_elevation_fn(BBOX, Z)
    lons = np.linspace(BBOX[0], BBOX[2], 10)
    lats = np.linspace(BBOX[1], BBOX[3], 10)
    # 노드에서 Z[i,j]와 정확 일치 (축순서 검증)
    for i in (0, 3, 9):
        for j in (0, 5, 9):
            assert np.isclose(elev(lons[j], lats[i]), Z[i, j])


def test_elevation_clips_outside_bbox():
    Z = _ramp_Z(10)
    elev = make_elevation_fn(BBOX, Z)
    # bbox 북쪽 밖 → 북쪽 경계값(80)으로 clip (외삽 안 함)
    outside = elev(126.988, 40.0)
    edge = elev(126.988, BBOX[3])
    assert np.isclose(outside, edge)


def test_grid_derived_from_Z_shape():
    # options.grid가 아니라 Z.shape에서 grid 유도 (클램프 안전)
    Z = _ramp_Z(7)  # 7x7
    elev = make_elevation_fn(BBOX, Z)  # grid 인자 없음
    assert np.isclose(elev(BBOX[0], BBOX[1]), 40.0)  # 남서 = 40
