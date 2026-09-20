"""도로중심선 소스 — VWorld WFS 도로중심선(lt_l_n3a0020000) → 표준 도로형.

2026-09-20 전환: NGII 연속수치지형도 다운로드(ngii_road)는 라이선스/보안 규제로 폐기.
도로중심선은 VWorld **WFS**(getFeature)에 정밀도로지도 `lt_l_n3a0020000`으로 실재
(라이브 API 검증: 계림동 1164건, `rdln`차로수·`rvwd`폭 속성 보유). Data API(/req/data)는
이 레이어를 서빙하지 않아 **WFS 전용** — WFS GeoJSON을 직접 파싱한다(vworld_sidewalk와 동형).

표준형은 ngii_road와 동일: [{"centerline": [(lon,lat), ...], "lanes": int, "width": float,
"median": bool}, ...]. marking.py가 차선 마킹 생성에 사용(convert(roads=)는 소스 무관·무변경).

주의(커버리지): 정밀도로지도는 전국 부분 커버(자율주행 매핑 지역 위주) — 계림동은 OK, 소도시·
농촌은 비어있을 수 있음. → [[ngii-data-sources]].
"""
from ._vworld import wfs_features

ROAD_LAYER = "lt_l_n3a0020000"   # VWorld WFS 도로중심선(정밀도로지도)


def _num(props, key, default):
    """properties[key] → default 타입 숫자. 결측/타입오류는 default(dbf 유래 문자열 방어)."""
    v = props.get(key)
    if v is None:
        return default
    try:
        return type(default)(v)
    except (TypeError, ValueError):
        try:                                 # "4.0" 같은 문자열이면 int("4.0") 실패 → float 경유
            return type(default)(float(v))
        except (TypeError, ValueError):
            return default


def parse_vworld_road(features):
    """WFS GeoJSON features → 표준 도로 리스트(EPSG:4326 centerline). 빈 결과는 [].

    LineString→도로 1, MultiLineString→파트별 도로 N(같은 lanes/width/median 상속).
    lanes=`rdln`(차로수), width=`rvwd`(도로폭 m), median=(`dvyn`=="CSU001"). <2점·선 아님은 제외.
    좌표는 이미 EPSG:4326(lon, lat, SRSNAME 지정) — 마킹 오프셋 계산(미터)은 marking.py가 재투영.
    """
    roads = []
    for f in features:
        g = f.get("geometry") or {}
        gtype = g.get("type")
        if gtype == "LineString":
            lines = [g["coordinates"]]
        elif gtype == "MultiLineString":
            lines = g["coordinates"]
        else:
            continue
        props = f.get("properties") or {}
        lanes = _num(props, "rdln", 0)
        width = _num(props, "rvwd", 0.0)
        median = props.get("dvyn") == "CSU001"
        for coords in lines:
            if len(coords) < 2:
                continue
            roads.append({
                "centerline": [(pt[0], pt[1]) for pt in coords],
                "lanes": lanes, "width": width, "median": median,
            })
    return roads


def fetch_vworld_road(bbox, api_key, max_depth=5):
    """bbox 도로중심선 fetch → 표준 도로 리스트(EPSG:4326). (네트워크, API키)

    레이어가 해당 지역에 없으면 빈 리스트(정상). 폐기된 NGII SHP 다운로드 방식의 API 대체.
    max_depth: WFS 1000건 상한 우회용 재귀 타일 분할 한계(_vworld.tile_fetch).
    """
    feats = wfs_features(bbox, api_key, ROAD_LAYER, max_depth)
    return parse_vworld_road(feats)
