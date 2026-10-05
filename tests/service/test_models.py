import pytest

from service.models import JobRequest, ALLOWED_FORMATS


def test_valid_request():
    r = JobRequest(bbox=[126.9155, 35.1589, 126.9265, 35.1679],
                   options={"formats": ["obj", "3ds"]})
    assert r.bbox[0] == 126.9155
    assert set(r.options["formats"]) <= ALLOWED_FORMATS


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
