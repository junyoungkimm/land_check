import io

import numpy as np
from PIL import Image
from terrain_engine.sources.terrarium import ORIGIN_3857, decode_terrarium, tile_bounds_3857


def _encode_terrarium(elev):
    """테스트용 역인코딩: elevation -> terrarium RGB PNG bytes."""
    v = np.round((np.asarray(elev, dtype=np.float64) + 32768.0) * 256.0).astype(np.int64)
    b = (v % 256).astype(np.uint8)
    g = ((v // 256) % 256).astype(np.uint8)
    r = (v // 65536).astype(np.uint8)
    img = Image.fromarray(np.stack([r, g, b], axis=-1), mode="RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_decode_terrarium_roundtrip():
    elev = np.array([[0.0, 100.5, -32.25], [1950.0, 8848.0, -431.0]])
    decoded = decode_terrarium(_encode_terrarium(elev))
    np.testing.assert_allclose(decoded, elev, atol=1.0 / 256.0)


def test_tile_bounds_3857_full_world():
    # z=0 타일 하나가 웹메르카토르 전체를 덮는다
    left, bottom, right, top = tile_bounds_3857(0, 0, 0)
    assert left == -ORIGIN_3857 and right == ORIGIN_3857
    assert bottom == -ORIGIN_3857 and top == ORIGIN_3857


def test_tile_bounds_3857_adjacency():
    # 이웃 타일과 경계가 정확히 만난다
    b1 = tile_bounds_3857(100, 50, 10)
    b2 = tile_bounds_3857(101, 50, 10)
    assert b1[2] == b2[0]  # right(100) == left(101)
