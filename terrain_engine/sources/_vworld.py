"""VWorld API 공통 — Data API 응답 상태 판정 + WFS getFeature 페이징.

Data API(/req/data): status 3분기 — OK=데이터, NOT_FOUND=정상 빈 결과, 그 외(ERROR 등)=
조용히 삼키지 않고 raise. 과거엔 세 소스가 `status != "OK": break`로 처리해 INVALID_KEY(키
만료·무효)를 NOT_FOUND(정상 빈 지역)와 구분 못 하고 모델을 통째로 비웠다(A4 백로그).
(buildings·cadastre·landcover 공용)

WFS(/req/wfs): Data API가 서빙 안 하는 정밀도로지도 레이어(보도구간·도로중심선)용. GeoJSON을
직접 파싱하며 wfs_features가 페이징을 담당. (vworld_sidewalk·vworld_road 공용)
"""
import json
import urllib.parse
import urllib.request

_WFS_URL = "https://api.vworld.kr/req/wfs"
_WFS_PAGE = 1000                                # VWorld WFS MAXFEATURES 상한


class VWorldError(RuntimeError):
    """VWorld가 status=ERROR(또는 예상외) 반환 — 대개 키/파라미터 문제. 무음 금지."""


def extract_features(js):
    """VWorld JSON 응답 → features 리스트.

    OK → featureCollection.features(빈 리스트일 수 있음),
    NOT_FOUND → [](그 지역/레이어에 데이터 없음, 정상),
    그 외(ERROR·미지 상태) → VWorldError(코드·메시지 노출).
    """
    resp = js.get("response", {})
    status = resp.get("status")
    if status == "OK":
        return resp["result"]["featureCollection"]["features"]
    if status == "NOT_FOUND":
        return []
    err = resp.get("error") or {}
    raise VWorldError(f"VWorld API status={status} "
                      f"code={err.get('code')} text={err.get('text')}")


def wfs_features(bbox, api_key, layer, max_pages=10):
    """VWorld WFS getFeature(GeoJSON) 페이징 → features 리스트. (네트워크, API키)

    WFS 규칙(라이브 검증): SRSNAME=EPSG:4326 필수(없으면 0건), MAXFEATURES≤1000,
    BBOX=minx,miny,maxx,maxy, OUTPUTFORMAT=application/json. 1000 미만 반환 시 마지막 페이지.
    에러 시 VWorld는 JSON 대신 XML ServiceException을 주므로 JSON 파싱 실패를 명시적으로 알린다.
    """
    lon_min, lat_min, lon_max, lat_max = bbox
    feats = []
    for page in range(max_pages):
        params = {"SERVICE": "WFS", "REQUEST": "GetFeature", "VERSION": "1.1.0",
                  "TYPENAME": layer, "SRSNAME": "EPSG:4326",
                  "BBOX": f"{lon_min},{lat_min},{lon_max},{lat_max}",
                  "MAXFEATURES": str(_WFS_PAGE), "STARTINDEX": str(page * _WFS_PAGE),
                  "OUTPUTFORMAT": "application/json",
                  "KEY": api_key, "DOMAIN": "localhost"}
        url = _WFS_URL + "?" + urllib.parse.urlencode(params)
        raw = urllib.request.urlopen(url, timeout=60).read()
        try:
            js = json.loads(raw)
        except (ValueError, json.JSONDecodeError) as e:
            raise RuntimeError(
                f"VWorld WFS({layer}) 비-JSON 응답(대개 키/파라미터 오류): "
                f"{raw[:200]!r}") from e
        fs = js.get("features") or []
        feats.extend(fs)
        if len(fs) < _WFS_PAGE:
            break
    return feats
