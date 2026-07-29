import numpy as np
import pytest
from terrain_engine.source import load_dem
from terrain_engine import source as source_mod
from terrain_engine.errors import BBoxOutsideDemError
from tests.conftest import BBOX, NODATA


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


def test_bbox_outside_dem_raises(synthetic_dem):
    with pytest.raises(BBoxOutsideDemError):
        load_dem(synthetic_dem, (10.0, 10.0, 10.01, 10.01))  # 대서양 어딘가


def test_nodata_hole_interpolated_with_warning(synthetic_dem_with_hole):
    LO, LA, Z, warnings = load_dem(synthetic_dem_with_hole, BBOX, grid=60)
    assert not np.any(Z == NODATA)          # 구멍이 채워짐
    assert np.all(np.isfinite(Z))
    assert 45 < Z.min() and Z.max() <= 251  # 보간값이 정상 범위
    assert any("NoData" in w for w in warnings)


def test_grid_clamped_with_warning(synthetic_dem, monkeypatch):
    monkeypatch.setattr(source_mod, "MAX_GRID", 40)  # 테스트 속도용 상한 축소
    LO, LA, Z, warnings = load_dem(synthetic_dem, BBOX, grid=100)
    assert Z.shape == (40, 40)
    assert any("다운샘플" in w for w in warnings)
