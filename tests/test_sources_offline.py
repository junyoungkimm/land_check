from terrain_engine.sources.osm_buildings import parse_osm_elements
from terrain_engine.sources.vworld_buildings import parse_vworld_buildings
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


def test_parse_vworld_buildings():
    feats = [
        {"geometry": {"type": "MultiPolygon",
                      "coordinates": [[[[126.98, 37.55], [126.981, 37.55],
                                        [126.981, 37.551], [126.98, 37.55]]]]},
         "properties": {"gro_flo_co": 15, "buld_nm": "금호아파트 101동"}},
        {"geometry": {"type": "Polygon",
                      "coordinates": [[[126.99, 37.56], [126.991, 37.56],
                                       [126.991, 37.561], [126.99, 37.56]]]},
         "properties": {"gro_flo_co": 0}},          # 층수 0 → levels 없음
        {"geometry": {"type": "Point", "coordinates": [126.98, 37.55]},
         "properties": {"gro_flo_co": 3}},           # 폴리곤 아님 → 제외
    ]
    bld = parse_vworld_buildings(feats)
    assert len(bld) == 2
    assert bld[0]["footprint"][0] == (126.98, 37.55)
    assert bld[0]["levels"] == 15
    assert bld[0]["name"] == "금호아파트 101동"
    assert "levels" not in bld[1]
    assert "name" not in bld[1]


def test_parse_vworld_buildings_multipart():
    feats = [
        {"geometry": {"type": "MultiPolygon",
                      "coordinates": [[[[126.98, 37.55], [126.981, 37.55],
                                        [126.981, 37.551], [126.98, 37.55]]],
                                      [[[126.99, 37.56], [126.991, 37.56],
                                        [126.991, 37.561], [126.99, 37.56]]]]},
         "properties": {"gro_flo_co": "5"}},         # 문자열 층수도 허용
    ]
    bld = parse_vworld_buildings(feats)
    assert len(bld) == 2                             # 파트별 1건 (지적과 동일 패턴)
    assert bld[0]["levels"] == 5 and bld[1]["levels"] == 5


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
