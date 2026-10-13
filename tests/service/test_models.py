import pytest

from service.models import (JobRequest, ALLOWED_FORMATS, is_empty_result,
                            is_sparse_result, SPARSE_BUILDING_THRESHOLD)


def test_valid_request():
    r = JobRequest(bbox=[126.9155, 35.1589, 126.9265, 35.1679],
                   options={"formats": ["obj", "3ds"]})
    assert r.bbox[0] == 126.9155
    assert set(r.options["formats"]) <= ALLOWED_FORMATS


def test_bbox_too_large_rejected():
    """전국급 과대 bbox → 거부(자원 상한, OOM/수시간 잡 방지)."""
    with pytest.raises(ValueError):
        JobRequest(bbox=[124.0, 33.0, 132.0, 43.0], options={"formats": ["obj"]})


def test_grid_too_large_rejected():
    """grid 상한 초과 → 거부."""
    with pytest.raises(ValueError):
        JobRequest(bbox=[126.9, 35.1, 126.91, 35.11],
                   options={"formats": ["obj"], "grid": 4000})


def test_site_scale_bbox_and_grid_ok():
    """대상지 단위(수 km)·실사용 grid=200은 통과."""
    r = JobRequest(bbox=[126.9155, 35.1589, 126.9265, 35.1679],
                   options={"formats": ["obj"], "grid": 200})
    assert r.options["grid"] == 200


def test_bbox_wrong_length_rejected():
    with pytest.raises(ValueError):
        JobRequest(bbox=[1, 2, 3], options={"formats": ["obj"]})


def test_bbox_min_ge_max_rejected():
    with pytest.raises(ValueError):
        JobRequest(bbox=[127.0, 35.2, 126.9, 35.1],   # west>east, south>north
                   options={"formats": ["obj"]})


def test_unknown_format_rejected():
    with pytest.raises(ValueError):
        JobRequest(bbox=[126.9, 35.1, 126.91, 35.11],
                   options={"formats": ["obj", "dwg"]})   # dwg 미지원


def test_empty_formats_rejected():
    with pytest.raises(ValueError):
        JobRequest(bbox=[126.9, 35.1, 126.91, 35.11], options={"formats": []})


# ── 빈 결과 판정(새만금처럼 건물·도로·지적 전무한 영역) ──────────────────────

def test_is_empty_result_true_when_all_zero():
    """건물·포장·지적 전부 0 = 사용자가 빈 땅/바다 선택 → empty."""
    assert is_empty_result({"n_buildings": 0, "n_pavement_polys": 0, "n_parcels": 0}) is True


def test_is_empty_result_false_when_any_content():
    assert is_empty_result({"n_buildings": 1, "n_pavement_polys": 0, "n_parcels": 0}) is False
    assert is_empty_result({"n_buildings": 0, "n_pavement_polys": 5, "n_parcels": 0}) is False
    assert is_empty_result({"n_buildings": 0, "n_pavement_polys": 0, "n_parcels": 142}) is False


def test_is_empty_result_missing_keys_treated_as_zero():
    """부분 dict도 안전 — 없는 키는 0으로."""
    assert is_empty_result({}) is True
    assert is_empty_result({"n_buildings": 3}) is False


# ── 희박/과소 판정(영역이 너무 작아 건물 몇 동만 — '휑', 비차단 안내) ──────────

def test_is_sparse_result_true_when_few_buildings_nonempty():
    """비어있진 않지만 건물이 임계 미만 = 과소 선택 → sparse(안내)."""
    assert is_sparse_result({"n_buildings": 3, "n_pavement_polys": 2, "n_parcels": 1}) is True


def test_is_sparse_result_false_when_many_buildings():
    assert is_sparse_result({"n_buildings": 100, "n_pavement_polys": 0, "n_parcels": 0}) is False


def test_is_sparse_result_false_when_empty():
    """완전 빈 영역은 empty 가드 담당 — sparse 아님(이중 안내 방지)."""
    assert is_sparse_result({"n_buildings": 0, "n_pavement_polys": 0, "n_parcels": 0}) is False


def test_is_sparse_result_threshold_boundary():
    t = SPARSE_BUILDING_THRESHOLD
    assert is_sparse_result({"n_buildings": t - 1, "n_parcels": 1}) is True
    assert is_sparse_result({"n_buildings": t, "n_parcels": 1}) is False
