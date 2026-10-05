from service import cache


def test_source_key_ignores_format_order_and_options():
    """소스 키 = bbox만. 포맷·옵션 무관(소스는 출력포맷에 독립)."""
    bbox = [126.9155, 35.1589, 126.9265, 35.1679]
    k1 = cache.source_key(bbox)
    k2 = cache.source_key(list(bbox))
    assert k1 == k2 and len(k1) == 16


def test_result_key_depends_on_bbox_and_options_but_not_format_order():
    """결과 키 = bbox + 옵션. 포맷 순서는 무관(정렬), 포맷 집합·플래그는 반영."""
    bbox = [126.9155, 35.1589, 126.9265, 35.1679]
    a = cache.result_key(bbox, {"formats": ["obj", "stl"], "flat_slabs": True})
    b = cache.result_key(bbox, {"formats": ["stl", "obj"], "flat_slabs": True})
    c = cache.result_key(bbox, {"formats": ["obj"], "flat_slabs": True})
    d = cache.result_key(bbox, {"formats": ["obj", "stl"], "flat_slabs": False})
    assert a == b          # 포맷 순서 무관
    assert a != c          # 포맷 집합 다르면 다른 키
    assert a != d          # 플래그 다르면 다른 키


def test_keys_differ_by_region():
    k1 = cache.source_key([126.9, 35.1, 126.91, 35.11])
    k2 = cache.source_key([127.0, 35.1, 127.01, 35.11])
    assert k1 != k2
