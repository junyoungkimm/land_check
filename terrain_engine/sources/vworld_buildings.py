"""국가 건물 소스 — VWorld 2D데이터 API(LT_C_SPBD). 표준 buildings 형식 생산.

지적(vworld_cadastre)과 동일 API·동일 키·동일 페이징. 속성: gro_flo_co(지상층수),
buld_nm(건물명). API키는 인자 주입(하드코딩 금지). crs=EPSG:4326.
"""
import json
import urllib.parse
import urllib.request


def parse_vworld_buildings(features):
    """VWorld LT_C_SPBD features → [{"footprint","levels"?,"name"?}] (표준 형식).

    Polygon/MultiPolygon 외곽 링 파트별 1건(지적과 동일 패턴). 층수는 gro_flo_co≥1일
    때만 levels로 포함(0/결측은 엔진 기본값에 위임).
    """
    out = []
    for f in features:
        g = f.get("geometry", {})
        props = f.get("properties", {})
        if g.get("type") == "Polygon":
            rings = [g["coordinates"][0]]
        elif g.get("type") == "MultiPolygon":
            rings = [poly[0] for poly in g["coordinates"]]
        else:
            continue
        b = {}
        try:
            levels = int(float(props.get("gro_flo_co")))
            if levels >= 1:
                b["levels"] = levels
        except (TypeError, ValueError):
            pass
        name = props.get("buld_nm")
        if name:
            b["name"] = name
        for r in rings:
            out.append({"footprint": [(pt[0], pt[1]) for pt in r], **b})
    return out


def fetch_vworld_buildings(bbox, api_key, max_pages=10):
    """bbox 건물 fetch → 표준 형식. (네트워크, API키 필요, 페이징)"""
    lon_min, lat_min, lon_max, lat_max = bbox
    out = []
    for page in range(1, max_pages + 1):
        params = {"service": "data", "version": "2.0", "request": "GetFeature",
                  "format": "json", "data": "LT_C_SPBD",
                  "geomFilter": f"BOX({lon_min},{lat_min},{lon_max},{lat_max})",
                  "crs": "EPSG:4326", "size": "1000", "page": str(page),
                  "key": api_key, "domain": "localhost"}
        url = "https://api.vworld.kr/req/data?" + urllib.parse.urlencode(params)
        js = json.loads(urllib.request.urlopen(url, timeout=60).read())
        if js["response"]["status"] != "OK":
            break
        feats = js["response"]["result"]["featureCollection"]["features"]
        out.extend(parse_vworld_buildings(feats))
        if len(feats) < 1000:
            break
    return out
