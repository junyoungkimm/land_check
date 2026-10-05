import pytest

from service.models import JobRequest, ALLOWED_FORMATS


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
