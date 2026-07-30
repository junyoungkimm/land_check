"""검증용 지적 소스 — VWorld 2D데이터 API(LP_PA_CBND_BUBUN). 표준 cadastre 형식.

스펙 §8: API키는 인자 주입(하드코딩 금지). crs=EPSG:4326 명시, 페이징, Polygon/MultiPolygon.
"""
import json
import urllib.parse
import urllib.request


def parse_vworld_features(features):
    """VWorld features → [{"boundary","jibun"}] (Polygon/MultiPolygon 모든 파트)."""
    out = []
    for f in features:
        g = f.get("geometry", {})
        jibun = f.get("properties", {}).get("jibun")
        if g.get("type") == "Polygon":
            rings = [g["coordinates"][0]]
        elif g.get("type") == "MultiPolygon":
            rings = [poly[0] for poly in g["coordinates"]]
        else:
            continue
        for r in rings:
            out.append({"boundary": [(pt[0], pt[1]) for pt in r], "jibun": jibun})
    return out


def fetch_vworld_cadastre(bbox, api_key, max_pages=10):
    """bbox 지적 fetch → 표준 형식. (네트워크, API키 필요, 페이징)"""
    lon_min, lat_min, lon_max, lat_max = bbox
    out = []
    for page in range(1, max_pages + 1):
        params = {"service": "data", "version": "2.0", "request": "GetFeature",
                  "format": "json", "data": "LP_PA_CBND_BUBUN",
                  "geomFilter": f"BOX({lon_min},{lat_min},{lon_max},{lat_max})",
                  "crs": "EPSG:4326", "size": "1000", "page": str(page),
                  "key": api_key, "domain": "localhost"}
        url = "https://api.vworld.kr/req/data?" + urllib.parse.urlencode(params)
        js = json.loads(urllib.request.urlopen(url, timeout=60).read())
        if js["response"]["status"] != "OK":
            break
        feats = js["response"]["result"]["featureCollection"]["features"]
        out.extend(parse_vworld_features(feats))
        if len(feats) < 1000:
            break
    return out
