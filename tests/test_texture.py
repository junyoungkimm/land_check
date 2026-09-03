import numpy as np
import pytest

from terrain_engine.landcover import CLASSES
from terrain_engine.texture import make_texture, planar_uv


def test_all_landcover_classes_have_texture():
    # CLASSES 확장 시 _CLASS_PARAMS 누락을 즉시 잡는 커버리지 스모크
    for cls in CLASSES:
        a = np.asarray(make_texture(cls))
        assert a.shape == (512, 512, 3) and a.dtype == np.uint8


def test_texture_deterministic():
    a = np.asarray(make_texture("road"))
    b = np.asarray(make_texture("road"))
    assert np.array_equal(a, b)


def test_texture_classes_differ():
    assert not np.array_equal(np.asarray(make_texture("road")),
                              np.asarray(make_texture("green")))


def test_texture_size_and_dtype():
    a = np.asarray(make_texture("forest"))
    assert a.shape == (512, 512, 3) and a.dtype == np.uint8


def test_texture_tileable_edges():
    # FFT 순환 경계 → 좌우/상하 가장자리 픽셀 차이가 작아야 함(seam 없음)
    a = np.asarray(make_texture("green")).astype(float)
    lr = np.abs(a[:, 0] - a[:, -1]).mean()
    tb = np.abs(a[0, :] - a[-1, :]).mean()
    assert lr < 12 and tb < 12   # uint8 스케일에서 미세


def test_planar_uv_tile_period():
    v = np.array([[0, 0, 0], [6, 0, 0], [0, 12, 0]], dtype=float)
    uv = planar_uv(v)
    assert np.allclose(uv, [[0, 0], [1, 0], [0, 2]])   # 6m=1타일


def test_make_texture_unknown_class():
    with pytest.raises(KeyError):
        make_texture("nonexistent")
