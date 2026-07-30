from terrain_engine.sources.osm_buildings import parse_osm_elements
from terrain_engine.sources.vworld_cadastre import parse_vworld_features


def test_parse_osm_elements():
    els = [
        {"type": "way", "geometry": [{"lon": 126.98, "lat": 37.55},
                                     {"lon": 126.981, "lat": 37.55},
                                     {"lon": 126.981, "lat": 37.551},
                                     {"lon": 126.98, "lat": 37.551}],
         "tags": {"building:levels": "5"}},
        {"type": "way", "geometry": [{"lon": 126.98, "lat": 37.55}],  # <4점
         "tags": {}},
    ]
    bld = parse_osm_elements(els)
    assert len(bld) == 1                       # 짧은 way 제외
    assert bld[0]["levels"] == 5
    assert bld[0]["footprint"][0] == (126.98, 37.55)


def test_parse_vworld_features():
    feats = [
        {"geometry": {"type": "Polygon",
                      "coordinates": [[[126.98, 37.55], [126.981, 37.55],
                                       [126.981, 37.551], [126.98, 37.55]]]},
         "properties": {"jibun": "31-8대"}},
        {"geometry": {"type": "MultiPolygon",
                      "coordinates": [[[[126.99, 37.56], [126.991, 37.56],
                                        [126.991, 37.561], [126.99, 37.56]]]]},
         "properties": {"jibun": "40대"}},
    ]
    parcels = parse_vworld_features(feats)
    assert len(parcels) == 2                   # MultiPolygon 파트 포함
    assert parcels[0]["jibun"] == "31-8대"
    assert parcels[0]["boundary"][0] == (126.98, 37.55)
