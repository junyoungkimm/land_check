import numpy as np
from terrain_engine.source import load_dem
from tests.conftest import BBOX


def test_load_dem_shape_and_orientation(synthetic_dem):
    LO, LA, Z, warnings = load_dem(synthetic_dem, BBOX, grid=60)
    assert LO.shape == LA.shape == Z.shape == (60, 60)
    assert warnings == []
    # 격자 방향 규약: row 0 = lat_min, 남→북 오름차순 (PoC·validate 인덱싱과 일치)
    assert LA[0, 0] == BBOX[1] and LA[-1, 0] == BBOX[3]
    assert LO[0, 0] == BBOX[0] and LO[0, -1] == BBOX[2]


def test_load_dem_elevations_match_hill(synthetic_dem):
    LO, LA, Z, _ = load_dem(synthetic_dem, BBOX, grid=60)
    # 가우시안 언덕: 50~250m, 언덕 중심(126.988, 37.5505)이 BBOX 안에 있으므로 최고점 200 이상
    assert 45 < Z.min() < 150
    assert 200 < Z.max() <= 251
    # 최고점 위치가 언덕 중심 근처
    r, c = np.unravel_index(np.argmax(Z), Z.shape)
    assert abs(LO[r, c] - 126.988) < 0.002 and abs(LA[r, c] - 37.5505) < 0.002
