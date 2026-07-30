"""검증용 건물 소스 — OpenStreetMap Overpass. 표준 buildings 형식 생산.

스펙 §8: 엔진 밖 pluggable 어댑터. ways만(relation 다중폴리곤 건물은 범위 밖).
"""
import json
import time
import urllib.parse
import urllib.request

OVERPASS = ["https://overpass-api.de/api/interpreter",
            "https://overpass.kumi.systems/api/interpreter"]


def parse_osm_elements(elements):
    """Overpass elements → [{"footprint","height","levels"}] (표준 형식)."""
    out = []
    for e in elements:
        if e.get("type") != "way" or "geometry" not in e:
            continue
        geom = e["geometry"]
        if len(geom) < 4:
            continue
        tags = e.get("tags", {})
        b = {"footprint": [(p["lon"], p["lat"]) for p in geom]}
        if "height" in tags:
            try:
                b["height"] = float(str(tags["height"]).replace("m", "").strip())
            except ValueError:
                pass
        if "building:levels" in tags:
            try:
                b["levels"] = int(float(tags["building:levels"]))
            except ValueError:
                pass
        out.append(b)
    return out


def fetch_osm_buildings(bbox):
    """bbox 건물 fetch → 표준 형식. (네트워크, 재시도+대체 엔드포인트)"""
    lon_min, lat_min, lon_max, lat_max = bbox
    q = (f'[out:json][timeout:90];'
         f'(way["building"]({lat_min},{lon_min},{lat_max},{lon_max}););out geom;')
    data = urllib.parse.urlencode({"data": q}).encode()
    last = None
    for ep in OVERPASS:
        for attempt in range(3):
            try:
                req = urllib.request.Request(ep, data=data,
                                             headers={"User-Agent": "terrain-engine"})
                els = json.loads(urllib.request.urlopen(req, timeout=120).read())["elements"]
                return parse_osm_elements(els)
            except Exception as e:
                last = e
                time.sleep(3 + attempt * 3)
    raise last
