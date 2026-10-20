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


def _lonlat_extent(ring):
    lons = [p[0] for p in ring]
    lats = [p[1] for p in ring]
    return max(lons) - min(lons), max(lats) - min(lats)


def test_parse_vworld_sidewalk_buffers_인도_line_to_strip():
    """수치지형도 인도(lt_l_n3a0033320) WFS 선형 → 폭 buffer로 얇은 띠 폴리곤(실무자 데이터).

    가로 선(126.92→126.922, 위도 고정)을 기본폭 2m로 buffer → 닫힌 띠 링.
    lon 범위≈선 길이, lat 범위≈폭(미터→도, 얇음). 도로변 인도 = 도로 따라 얇은 띠.
    """
    feats = [
        {"geometry": {"type": "LineString",
                      "coordinates": [[126.92, 35.16], [126.922, 35.16]]},
         "properties": {"kind_nm": "인도", "widt": 0}},
    ]
    lc = parse_vworld_sidewalk(feats)
    assert len(lc) == 1 and lc[0]["class"] == "sidewalk"
    assert len(lc[0]["rings"]) == 1
    ring = lc[0]["rings"][0]
    assert ring[0] == ring[-1]                         # 닫힌 링(폴리곤)
    assert len(ring) >= 4
    dlon, dlat = _lonlat_extent(ring)
    assert 0.0015 < dlon < 0.0025                      # 선 길이(~180m) 근방
    assert 0 < dlat < 0.0003                           # 폭(~2m)만큼만 얇게 두꺼움


def test_parse_vworld_sidewalk_closed_ring_used_directly():
    """★버그수정: 닫힌 인도 링 = 실제 인도 면 경계 → buffer로 부풀리지 말고 그대로 면(오차 0).

    수치지형도 인도는 대부분 닫힌 링(면 경계)이라 폭 buffer 불필요·유해. 링 좌표 그대로 사용.
    """
    ring = [(126.92, 35.16), (126.9202, 35.16), (126.9202, 35.1602),
            (126.92, 35.1602), (126.92, 35.16)]        # 닫힌 사각 링
    feats = [{"geometry": {"type": "LineString", "coordinates": ring},
              "properties": {"kind_nm": "인도", "widt": 0}}]
    lc = parse_vworld_sidewalk(feats)
    assert len(lc) == 1 and len(lc[0]["rings"]) == 1
    out = lc[0]["rings"][0]
    assert len(out) == len(ring)                        # 점 증식 없음(buffer 아님)
    assert out[0] == (126.92, 35.16)                    # 입력 코너 그대로(부풀림 없음)
    assert out == ring                                  # 실제 인도 면 = 데이터 그대로


def test_parse_vworld_sidewalk_excludes_자전거도로():
    """kind_nm=='인도'만 sidewalk — 자전거도로는 실무자 4클래스(도로/인도/녹지/하천) 밖이라 제외."""
    feats = [
        {"geometry": {"type": "LineString",
                      "coordinates": [[126.92, 35.16], [126.922, 35.16]]},
         "properties": {"kind_nm": "인도", "widt": 0}},
        {"geometry": {"type": "LineString",
                      "coordinates": [[126.93, 35.17], [126.932, 35.17]]},
         "properties": {"kind_nm": "자전거도로", "widt": 0}},
    ]
    lc = parse_vworld_sidewalk(feats)
    assert len(lc) == 1
    assert len(lc[0]["rings"]) == 1                    # 인도 1개만(자전거 제외)


def test_parse_vworld_sidewalk_multilinestring_parts():
    """MultiLineString 인도 → 파트별 띠 링 N개."""
    feats = [
        {"geometry": {"type": "MultiLineString",
                      "coordinates": [[[126.92, 35.16], [126.922, 35.16]],
                                      [[126.93, 35.17], [126.932, 35.17]]]},
         "properties": {"kind_nm": "인도", "widt": 0}},
    ]
    lc = parse_vworld_sidewalk(feats)
    assert len(lc) == 1
    assert len(lc[0]["rings"]) == 2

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


from terrain_engine.sources._vworld import tile_fetch


def test_tile_fetch_no_split_under_cap():
    """타일이 cap 미만이면 분할 없이 1회 요청 — 불필요한 재귀/요청 방지."""
    calls = []

    def fetch_tile(bbox):
        calls.append(bbox)
        return [{"id": "A"}, {"id": "B"}]

    got = tile_fetch((0.0, 0.0, 1.0, 1.0), fetch_tile, cap=1000, max_depth=3)
    assert len(calls) == 1                               # cap 미만 → 분할 안 함
    assert {f["id"] for f in got} == {"A", "B"}


def test_tile_fetch_recurses_and_dedups_when_capped():
    """cap에 걸려 잘린 타일은 4분할 재귀로 완전 수집, feature id로 dedup.

    VWorld WFS는 STARTINDEX 페이징 미지원(오프셋 무시+과대 STARTINDEX는 에러) — 상한(1000)에
    걸린 타일은 조용히 잘리므로 bbox 재귀 분할이 유일한 완전수집 경로(계림동 도로 1000→1164 재현).
    y축은 데이터가 없어 분할해도 같은 점이 양쪽 타일에 걸림 → id dedup 필수.
    """
    pts = [{"id": i, "x": 0.05 + 0.1 * i} for i in range(10)]   # x=0.05..0.95, cap 초과

    def fetch_tile(bbox):
        lo, _la, hi, _ha = bbox
        inside = [p for p in pts if lo <= p["x"] < hi]
        return inside[:3]                                # 서버 상한 3 모사(초과분 잘림)

    got = tile_fetch((0.0, 0.0, 1.0, 1.0), fetch_tile, cap=3, max_depth=6)
    assert {f["id"] for f in got} == {p["id"] for p in pts}    # 잘림 복구·전부 수집


def test_tile_fetch_stops_at_max_depth():
    """극단 밀도로 끝까지 cap이면 max_depth에서 멈춘다(무한재귀·폭주 방어) — 예외 없이 반환."""
    seq = [0]

    def fetch_tile(bbox):
        seq[0] += 1
        return [{"id": f"{seq[0]}-{k}"} for k in range(3)]     # 항상 cap=3(절대 안 줄어듦)

    got = tile_fetch((0.0, 0.0, 1.0, 1.0), fetch_tile, cap=3, max_depth=2)
    assert isinstance(got, list) and len(got) > 0            # 터지지 않고 종료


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


from terrain_engine.sources import vworld_road_surface


def test_fetch_vworld_road_surface_wraps_wfs_as_road(monkeypatch):
    """WFS 실측 도로경계면 features → road 클래스 landcover(파서 재사용). Point 제외."""
    fake = [
        {"geometry": {"type": "Polygon",
                      "coordinates": [[[126.98, 37.55], [126.981, 37.55],
                                       [126.981, 37.551], [126.98, 37.55]]]}},
        {"geometry": {"type": "MultiPolygon",
                      "coordinates": [[[[126.99, 37.56], [126.991, 37.56],
                                        [126.991, 37.561], [126.99, 37.56]]]]}},
        {"geometry": {"type": "Point", "coordinates": [126.98, 37.55]}},  # 폴리곤 아님 → 제외
    ]
    captured = {}

    def fake_wfs(bbox, api_key, layer, max_depth=5):
        captured["layer"] = layer
        captured["bbox"] = bbox
        return fake

    monkeypatch.setattr("terrain_engine.sources._vworld.wfs_features", fake_wfs)
    lc = vworld_road_surface.fetch_vworld_road_surface(
        (126.9, 37.5, 127.0, 37.6), "KEY")
    assert len(lc) == 1 and lc[0]["class"] == "road"
    assert len(lc[0]["rings"]) == 2                 # Polygon 1 + MultiPolygon 파트 1
    assert lc[0]["rings"][0][0] == (126.98, 37.55)
    assert captured["layer"] == "lt_c_n3a0010000"   # 올바른 레이어 전달(arg 순서/레이어 가드)
    assert captured["bbox"] == (126.9, 37.5, 127.0, 37.6)


def test_fetch_vworld_road_surface_empty(monkeypatch):
    """빈 지역(레이어 없음) → 빈 리스트."""
    monkeypatch.setattr("terrain_engine.sources._vworld.wfs_features",
                        lambda *a, **k: [])
    assert vworld_road_surface.fetch_vworld_road_surface(
        (126.9, 37.5, 127.0, 37.6), "KEY") == []


def test_landcover_layer_codes_excludes_road():
    """도로 면은 수치지형도 실측(vworld_road_surface)으로 분리 — upisuq 피복엔 road 없음."""
    from terrain_engine.sources.vworld_landcover import LAYER_CODES
    assert "road" not in LAYER_CODES
    assert set(LAYER_CODES) == {"parking", "green"}
