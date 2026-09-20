"""보도(sidewalk) 소스 — VWorld WFS 보도구간(lt_c_a4subsidiarysection) → 표준 landcover.

2026-09-20 전환: NGII 연속수치지형도 다운로드(ngii_sidewalk)는 라이선스/보안 규제로 폐기.
보도는 VWorld **WFS**(getFeature)에 정밀도로지도 `lt_c_a4subsidiarysection`(보도구간)으로 실재
(라이브 API 검증: 계림동 106건 MultiPolygon). Data API(/req/data)는 이 레이어를 서빙하지 않아
**WFS 전용** — 그래서 다른 vworld_* 리더(Data API)와 달리 WFS GeoJSON을 직접 파싱한다.

표준 형식은 다른 피복 소스와 동형: [{"class": "sidewalk", "rings": [[(lon,lat), ...], ...]}].
보도구간은 이미 면(Polygon/MultiPolygon)이라 폭 buffer 불필요(ngii_sidewalk의 선형+widt와 대비).

주의(커버리지): 정밀도로지도는 전국 부분 커버(자율주행 매핑 지역 위주) — 계림동은 OK, 소도시·
농촌은 비어있을 수 있음. 도로중심선(수치지형도)과 달리 전국 완전 커버 아님. → [[ngii-data-sources]].
"""
from ._vworld import wfs_features

SIDEWALK_LAYER = "lt_c_a4subsidiarysection"   # VWorld WFS 보도구간(정밀도로지도)


def parse_vworld_sidewalk(features):
    """WFS GeoJSON features → [{"class": "sidewalk", "rings": [...]}] (표준 형식, 최대 1항목).

    Polygon/MultiPolygon 외곽 링만(홀 무시 — 다른 피복 소스와 동일). 좌표는 이미 EPSG:4326
    (lon, lat, SRSNAME 지정). 빈 결과는 [].
    """
    rings = []
    for f in features:
        g = f.get("geometry") or {}
        if g.get("type") == "Polygon":
            rs = [g["coordinates"][0]]
        elif g.get("type") == "MultiPolygon":
            rs = [poly[0] for poly in g["coordinates"]]
        else:
            continue
        rings.extend([[(pt[0], pt[1]) for pt in r] for r in rs])
    return [{"class": "sidewalk", "rings": rings}] if rings else []


def fetch_vworld_sidewalk(bbox, api_key, max_depth=5):
    """bbox 보도구간 fetch → 표준 sidewalk landcover(EPSG:4326 rings). (네트워크, API키)

    레이어가 해당 지역에 없으면 빈 리스트(정상). 폐기된 NGII SHP 다운로드 방식의 API 대체.
    max_depth: WFS 1000건 상한 우회용 재귀 타일 분할 한계(_vworld.tile_fetch).
    """
    feats = wfs_features(bbox, api_key, SIDEWALK_LAYER, max_depth)
    return parse_vworld_sidewalk(feats)
