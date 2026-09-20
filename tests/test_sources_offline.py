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


import pytest

from terrain_engine.sources._vworld import VWorldError, extract_features


def test_extract_features_ok():
    js = {"response": {"status": "OK", "result": {"featureCollection":
          {"features": [{"a": 1}, {"a": 2}]}}}}
    assert extract_features(js) == [{"a": 1}, {"a": 2}]


def test_extract_features_not_found_is_empty():
    """NOT_FOUND = 그 지역/레이어에 데이터 없음(정상) → 빈 리스트."""
    assert extract_features({"response": {"status": "NOT_FOUND"}}) == []


def test_extract_features_error_raises_loud():
    """ERROR(키 만료·무효 등)는 조용히 빈 결과로 삼키지 않고 raise — 코드 노출."""
    js = {"response": {"status": "ERROR",
          "error": {"code": "INVALID_KEY", "text": "인증키 오류"}}}
    with pytest.raises(VWorldError) as ei:
        extract_features(js)
    assert "INVALID_KEY" in str(ei.value)


def test_extract_features_unknown_status_raises():
    """예상 못 한 상태도 무음 금지 — raise."""
    with pytest.raises(VWorldError):
        extract_features({"response": {"status": "WAT"}})


from terrain_engine.sources.vworld_landcover import (
    derive_landcover_from_cadastre, parse_vworld_landcover)


def test_parse_vworld_landcover():
    feats = [
        {"geometry": {"type": "Polygon",
                      "coordinates": [[[126.98, 37.55], [126.981, 37.55],
                                       [126.981, 37.551], [126.98, 37.55]]]}},
        {"geometry": {"type": "MultiPolygon",
                      "coordinates": [[[[126.99, 37.56], [126.991, 37.56],
                                        [126.991, 37.561], [126.99, 37.56]]],
                                      [[[126.97, 37.54], [126.971, 37.54],
                                        [126.971, 37.541], [126.97, 37.54]]]]}},
        {"geometry": {"type": "Point", "coordinates": [126.98, 37.55]}},  # 제외
    ]
    lc = parse_vworld_landcover(feats, "road")
    assert len(lc) == 1 and lc[0]["class"] == "road"
    assert len(lc[0]["rings"]) == 3               # Polygon 1 + MultiPolygon 파트 2
    assert lc[0]["rings"][0][0] == (126.98, 37.55)
    assert parse_vworld_landcover([], "road") == []   # 빈 결과는 빈 리스트


from terrain_engine.sources.vworld_sidewalk import parse_vworld_sidewalk


def test_parse_vworld_sidewalk():
    """VWorld 보도구간(lt_c_a4subsidiarysection) WFS GeoJSON → 표준 landcover(class=sidewalk).

    보도구간은 이미 면(MultiPolygon)이라 폭 buffer 불필요 — Polygon/MultiPolygon 외곽 링만.
    """
    feats = [
        {"geometry": {"type": "MultiPolygon",
                      "coordinates": [[[[126.92, 35.16], [126.921, 35.16],
                                        [126.921, 35.161], [126.92, 35.16]]],
                                      [[[126.93, 35.17], [126.931, 35.17],
                                        [126.931, 35.171], [126.93, 35.17]]]]},
         "properties": {"name": "보도"}},
        {"geometry": {"type": "Polygon",
                      "coordinates": [[[126.94, 35.15], [126.941, 35.15],
                                       [126.941, 35.151], [126.94, 35.15]]]},
         "properties": {"name": "보도"}},
        {"geometry": {"type": "LineString",           # 폴리곤 아님 → 제외
                      "coordinates": [[126.92, 35.16], [126.921, 35.161]]}},
    ]
    lc = parse_vworld_sidewalk(feats)
    assert len(lc) == 1 and lc[0]["class"] == "sidewalk"
    assert len(lc[0]["rings"]) == 3                    # MultiPolygon 파트 2 + Polygon 1
    assert lc[0]["rings"][0][0] == (126.92, 35.16)
    assert parse_vworld_sidewalk([]) == []             # 빈 결과는 빈 리스트


from terrain_engine.sources.vworld_road import parse_vworld_road


def test_parse_vworld_road():
    """VWorld 도로중심선(lt_l_n3a0020000) WFS GeoJSON → 표준 도로형(centerline/lanes/width/median).

    LineString→도로 1, MultiLineString→파트별 도로 N(같은 속성 상속). rdln 차로수·rvwd 폭·
    dvyn=='CSU001' 분리대. dbf 유래 문자열 숫자 방어. 선 아님/<2점은 제외.
    """
    feats = [
        {"geometry": {"type": "LineString",
                      "coordinates": [[126.92, 35.16], [126.921, 35.161]]},
         "properties": {"rdln": 4, "rvwd": 25.6, "dvyn": "CSU001"}},
        {"geometry": {"type": "MultiLineString",
                      "coordinates": [[[126.93, 35.17], [126.931, 35.17]],
                                      [[126.94, 35.15], [126.941, 35.151]]]},
         "properties": {"rdln": "2", "rvwd": "8.0", "dvyn": "CSU002"}},  # 문자열 방어
        {"geometry": {"type": "LineString",           # <2점 → 제외
                      "coordinates": [[126.95, 35.18]]},
         "properties": {"rdln": 1}},
        {"geometry": {"type": "Polygon",              # 선 아님 → 제외
                      "coordinates": [[[126.92, 35.16], [126.921, 35.16],
                                       [126.921, 35.161], [126.92, 35.16]]]},
         "properties": {}},
    ]
    roads = parse_vworld_road(feats)
    assert len(roads) == 3                             # LineString 1 + MultiLineString 파트 2
    assert roads[0]["lanes"] == 4 and abs(roads[0]["width"] - 25.6) < 1e-6
    assert roads[0]["median"] is True
    assert roads[0]["centerline"][0] == (126.92, 35.16)
    assert roads[1]["lanes"] == 2 and abs(roads[1]["width"] - 8.0) < 1e-6   # 문자열→숫자
    assert roads[1]["median"] is False
    assert roads[2]["lanes"] == 2                      # MultiLineString 2번째 파트도 속성 상속
    assert parse_vworld_road([]) == []                 # 빈 결과는 빈 리스트


from terrain_engine.sources.ngii_sidewalk import (
    load_ngii_sidewalk, parse_ngii_sidewalk)


def test_parse_ngii_sidewalk():
    """NGII 보도 features → 표준 landcover(class=sidewalk). Polygon/MultiPolygon 외곽 링만."""
    feats = [
        {"geometry": {"type": "Polygon",
                      "coordinates": [[[126.98, 37.55], [126.981, 37.55],
                                       [126.981, 37.551], [126.98, 37.55]]]}},
        {"geometry": {"type": "MultiPolygon",
                      "coordinates": [[[[126.99, 37.56], [126.991, 37.56],
                                        [126.991, 37.561], [126.99, 37.56]]]]}},
        {"geometry": {"type": "LineString",           # 폴리곤 아님 → 제외
                      "coordinates": [[126.98, 37.55], [126.981, 37.551]]}},
    ]
    lc = parse_ngii_sidewalk(feats)
    assert len(lc) == 1 and lc[0]["class"] == "sidewalk"
    assert len(lc[0]["rings"]) == 2                    # Polygon 1 + MultiPolygon 파트 1
    assert lc[0]["rings"][0][0] == (126.98, 37.55)
    assert parse_ngii_sidewalk([]) == []               # 빈 결과는 빈 리스트


def test_load_ngii_sidewalk_from_shp(tmp_path):
    """선형 보도 SHP → 열린선 폭 buffer + 닫힌링 면 + 5179→4326 재투영(실포맷 반영)."""
    import shapefile
    from pyproj import CRS
    base = str(tmp_path / "N3L_A0033320")
    w = shapefile.Writer(base, shapeType=shapefile.POLYLINE)
    w.field("widt", "N", size=24, decimal=15)
    w.line([[(947160, 1685360), (947180, 1685460)]])        # 열린 선(폭 3m)
    w.record(3.0)
    w.line([[(947200, 1685300), (947230, 1685300),          # 닫힌 링(폭 0 → 면 직접)
             (947230, 1685330), (947200, 1685300)]])
    w.record(0.0)
    w.close()
    (tmp_path / "N3L_A0033320.prj").write_text(
        CRS.from_epsg(5179).to_wkt(), encoding="utf-8")

    out = load_ngii_sidewalk(base + ".shp")
    assert len(out) == 1 and out[0]["class"] == "sidewalk"
    assert len(out[0]["rings"]) == 2                         # buffer 폴리곤 + 닫힌링 폴리곤
    lon, lat = out[0]["rings"][0][0]
    assert 126.90 < lon < 126.95 and 35.15 < lat < 35.18    # 계림동 4326 범위


def test_load_ngii_sidewalk_needs_pyshp_or_crs(tmp_path):
    """좌표계 불명(.prj 없음·source_epsg 미지정)이면 명시적 ValueError."""
    import shapefile
    base = str(tmp_path / "nocrs")
    w = shapefile.Writer(base, shapeType=shapefile.POLYLINE)
    w.field("widt", "N", size=10, decimal=2)
    w.line([[(947160, 1685360), (947180, 1685460)]]); w.record(2.0)
    w.close()
    with pytest.raises(ValueError):
        load_ngii_sidewalk(base + ".shp")                   # .prj 없음


def test_load_ngii_road_from_shp(tmp_path):
    """NGII 도로중심선 SHP → 표준형(centerline 4326·lanes·width·median). 5179→4326 재투영."""
    import shapefile
    from pyproj import CRS
    from terrain_engine.sources.ngii_road import load_ngii_road
    base = str(tmp_path / "N3L_A0020000")
    w = shapefile.Writer(base, shapeType=shapefile.POLYLINE)
    w.field("rdln", "N", size=10, decimal=0)   # 차로수
    w.field("rvwd", "N", size=24, decimal=15)  # 도로폭 m
    w.field("dvyn", "C", size=6)               # 분리대 코드
    w.line([[(947160, 1685360), (947180, 1685460)]])   # 4차로 간선
    w.record(4, 25.6, "CSU001")
    w.line([[(947200, 1685300), (947230, 1685300)]])   # 1차로 골목
    w.record(1, 3.0, "CSU002")
    w.close()
    (tmp_path / "N3L_A0020000.prj").write_text(
        CRS.from_epsg(5179).to_wkt(), encoding="utf-8")

    out = load_ngii_road(base + ".shp")
    assert len(out) == 2
    r0 = out[0]
    assert r0["lanes"] == 4 and abs(r0["width"] - 25.6) < 1e-6 and r0["median"] is True
    assert out[1]["lanes"] == 1 and out[1]["median"] is False
    lon, lat = r0["centerline"][0]
    assert 126.90 < lon < 126.95 and 35.15 < lat < 35.18   # 계림동 4326


def test_derive_landcover_from_cadastre():
    """표준 cadastre 리스트([{"boundary","jibun"}]) 재활용 — 지목 파생(스펙 §2)."""
    cad = [
        {"boundary": [(126.98, 37.55), (126.981, 37.55), (126.981, 37.551)],
         "jibun": "산5-1임"},
        {"boundary": [(126.99, 37.56), (126.991, 37.56), (126.991, 37.561)],
         "jibun": "10-2천"},
        {"boundary": [(126.96, 37.53), (126.961, 37.53), (126.961, 37.531)],
         "jibun": "7구"},
        {"boundary": [(126.97, 37.54), (126.971, 37.54), (126.971, 37.541)],
         "jibun": "31-8대"},                       # 대지 → 파생 없음
        {"boundary": [(126.95, 37.52), (126.951, 37.52), (126.951, 37.521)],
         "jibun": None},                           # 지번 없음 → 파생 없음
    ]
    lc = derive_landcover_from_cadastre(cad)
    by = {i["class"]: i["rings"] for i in lc}
    assert set(by) == {"forest", "water"}
    assert len(by["forest"]) == 1                  # 임
    assert len(by["water"]) == 2                   # 천 + 구
    assert by["forest"][0][0] == (126.98, 37.55)
