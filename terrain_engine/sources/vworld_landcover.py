"""검증용 피복 소스 — VWorld 도시계획시설(UPISUQ) + 지적 지목 파생. 표준 landcover 형식.

지적(vworld_cadastre)과 동일 API·동일 키·동일 페이징. API키는 인자 주입(하드코딩 금지).
주의: UPISUQ15x는 "도시계획시설"이라 실제 현황과 다를 수 있음(스펙 §1 알려진 한계).
"지번 끝 글자=지목" 관행은 VWorld 특화 지식 → 엔진이 아닌 여기(sources/)에 위치.
"""
import json
import urllib.parse
import urllib.request

LAYER_CODES = {"road": "LT_C_UPISUQ151", "parking": "LT_C_UPISUQ152",
               "green": "LT_C_UPISUQ153"}
JIMOK_MAP = {"임": "forest", "천": "water", "구": "water", "유": "water"}


def parse_vworld_landcover(features, cls):
    """VWorld features → [{"class","rings"}] (표준 형식, 최대 1항목).

    Polygon/MultiPolygon 외곽 링만(홀 무시 — 스펙 §1). 빈 결과는 [].
    """
    rings = []
    for f in features:
        g = f.get("geometry", {})
        if g.get("type") == "Polygon":
            rs = [g["coordinates"][0]]
        elif g.get("type") == "MultiPolygon":
            rs = [poly[0] for poly in g["coordinates"]]
        else:
            continue
        rings.extend([[(pt[0], pt[1]) for pt in r] for r in rs])
    return [{"class": cls, "rings": rings}] if rings else []


def fetch_vworld_landcover(bbox, api_key, max_pages=20):  # 도로 폴리곤 다수 지역 대비 — 지적(10)보다 여유
    """bbox 피복(road/parking/green) fetch → 표준 형식. (네트워크, API키, 페이징)

    레이어가 해당 지역에 없으면(NOT_FOUND) 그 클래스만 조용히 비운다.
    """
    lon_min, lat_min, lon_max, lat_max = bbox
    out = []
    for cls, code in LAYER_CODES.items():
        feats = []
        for page in range(1, max_pages + 1):
            params = {"service": "data", "version": "2.0", "request": "GetFeature",
                      "format": "json", "data": code,
                      "geomFilter": f"BOX({lon_min},{lat_min},{lon_max},{lat_max})",
                      "crs": "EPSG:4326", "size": "1000", "page": str(page),
                      "key": api_key, "domain": "localhost"}
            url = "https://api.vworld.kr/req/data?" + urllib.parse.urlencode(params)
            js = json.loads(urllib.request.urlopen(url, timeout=60).read())
            if js["response"]["status"] != "OK":
                break
            fs = js["response"]["result"]["featureCollection"]["features"]
            feats.extend(fs)
            if len(fs) < 1000:
                break
        out.extend(parse_vworld_landcover(feats, cls))
    return out


def derive_landcover_from_cadastre(cadastre):
    """표준 cadastre 리스트([{"boundary","jibun"}]) → 지목 파생 landcover.

    입력은 fetch_vworld_cadastre 반환값 재활용 — 별도 API 호출 없음.
    """
    by_cls = {}
    for c in cadastre:
        jibun = c.get("jibun") or ""
        cls = JIMOK_MAP.get(jibun[-1:]) if jibun else None
        if cls:
            by_cls.setdefault(cls, []).append([tuple(p) for p in c["boundary"]])
    return [{"class": cls, "rings": rings} for cls, rings in by_cls.items()]
