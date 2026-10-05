"""캐시 키 산출 — 소스 캐시(bbox)·결과 캐시(bbox+옵션). 정확 키 일치(공간 포함 아님)."""
import hashlib
import json


def _bbox_norm(bbox):
    return tuple(round(float(x), 7) for x in bbox)   # ~1cm 격자로 반올림


def _sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def source_key(bbox):
    """소스(건물·지적·피복·DEM) 캐시 키 — bbox만(출력 포맷 무관)."""
    return _sha({"bbox": _bbox_norm(bbox)})


def result_key(bbox, options):
    """결과 zip 캐시 키 — bbox + 정규화 옵션. formats는 정렬해 순서 무관."""
    opt = dict(options)
    if "formats" in opt:
        opt["formats"] = sorted(opt["formats"])
    return _sha({"bbox": _bbox_norm(bbox), "options": opt})
