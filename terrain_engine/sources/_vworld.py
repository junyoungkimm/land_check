"""VWorld API 공통 — Data API 응답 상태 판정 + WFS getFeature 페이징.

Data API(/req/data): status 3분기 — OK=데이터, NOT_FOUND=정상 빈 결과, 그 외(ERROR 등)=
조용히 삼키지 않고 raise. 과거엔 세 소스가 `status != "OK": break`로 처리해 INVALID_KEY(키
만료·무효)를 NOT_FOUND(정상 빈 지역)와 구분 못 하고 모델을 통째로 비웠다(A4 백로그).
(buildings·cadastre·landcover 공용)

WFS(/req/wfs): Data API가 서빙 안 하는 수치지형도 N3A 레이어(인도·도로중심선)용. GeoJSON을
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


def tile_fetch(bbox, fetch_tile, cap, max_depth):
    """bbox를 재귀 4분할하며 fetch_tile로 완전 수집 → features 리스트(feature 'id'로 dedup).

    VWorld WFS는 STARTINDEX 페이징을 지원하지 않는다(라이브 검증: 오프셋 무시하고 매번 첫 cap개
    반환, 과대 STARTINDEX는 XML 에러). 그래서 MAXFEATURES(cap) 상한에 걸린(=len==cap, 잘림 의심)
    타일을 4분할 재귀해 각 타일을 cap 미만으로 낮추고 id로 중복 제거하는 게 유일한 완전수집 경로다.
    (계림동 도로중심선: 1타일 1000 잘림 → 2x2 유니크 1164 재현.) 경계에 걸친 지오메트리가 인접
    타일에 중복 등장하므로 dedup 필수. max_depth 도달 시 잘린 채 채택(극단 밀도 폭주 방어).

    fetch_tile(bbox)->features: 단일 WFS 요청(순수 로직과 네트워크 분리 — 테스트 가능).
    """
    seen = {}

    def visit(b, depth):
        fs = fetch_tile(b)
        if len(fs) >= cap and depth < max_depth:       # 상한에 걸림(잘림 의심) → 4분할
            lo, la, hi, ha = b
            mx, my = (lo + hi) / 2, (la + ha) / 2
            for sub in ((lo, la, mx, my), (mx, la, hi, my),
                        (lo, my, mx, ha), (mx, my, hi, ha)):
                visit(sub, depth + 1)
        else:                                          # 잘림 아님(또는 max_depth) → 채택
            for i, f in enumerate(fs):
                seen[f.get("id", (depth, i, id(f)))] = f

    visit(bbox, 0)
    return list(seen.values())


def wfs_features(bbox, api_key, layer, max_depth=5):
    """VWorld WFS getFeature(GeoJSON) → features 리스트(재귀 타일링·완전수집). (네트워크, API키)

    WFS 규칙(라이브 검증): SRSNAME=EPSG:4326 필수(없으면 0건), MAXFEATURES≤1000,
    BBOX=minx,miny,maxx,maxy, OUTPUTFORMAT=application/json. STARTINDEX 페이징은 미지원 →
    tile_fetch가 bbox 재귀 분할로 cap(1000) 상한을 우회한다(자세한 사유는 tile_fetch 참조).
    에러 시 VWorld는 JSON 대신 XML ServiceException을 주므로 JSON 파싱 실패를 명시적으로 알린다.
    """
    def fetch_tile(b):
        lon_min, lat_min, lon_max, lat_max = b
        params = {"SERVICE": "WFS", "REQUEST": "GetFeature", "VERSION": "1.1.0",
                  "TYPENAME": layer, "SRSNAME": "EPSG:4326",
                  "BBOX": f"{lon_min},{lat_min},{lon_max},{lat_max}",
                  "MAXFEATURES": str(_WFS_PAGE), "OUTPUTFORMAT": "application/json",
                  "KEY": api_key, "DOMAIN": "localhost"}
        url = _WFS_URL + "?" + urllib.parse.urlencode(params)
        raw = urllib.request.urlopen(url, timeout=60).read()
        try:
            js = json.loads(raw)
        except (ValueError, json.JSONDecodeError) as e:
            raise RuntimeError(
                f"VWorld WFS({layer}) 비-JSON 응답(대개 키/파라미터 오류): "
                f"{raw[:200]!r}") from e
        return js.get("features") or []

    return tile_fetch(bbox, fetch_tile, _WFS_PAGE, max_depth)
