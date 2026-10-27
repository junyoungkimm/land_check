from service import sources


# fetch_all의 BlobStore 경유 캐시 재사용 테스트는 tests/service/test_sources_cache.py로
# 이전(T5: cache_dir → store+stage_dir 리팩터로 구 시그니처 테스트가 대체됨).


def test_fetch_layers_composes_landcover_from_all_sources(monkeypatch, tmp_path):
    """_fetch_layers landcover 조립 — 각 소스 정확히 1회(실측 도로면 누락·중복·upisuq road 재유입 가드)."""
    monkeypatch.setattr(sources, "fetch_terrarium", lambda *a, **k: None)
    monkeypatch.setattr(sources, "fetch_vworld_cadastre", lambda *a, **k: [{"cad": 1}])
    monkeypatch.setattr(sources, "fetch_vworld_landcover",
                        lambda *a, **k: [{"class": "parking"}, {"class": "green"}])
    monkeypatch.setattr(sources, "fetch_vworld_road_surface",
                        lambda *a, **k: [{"class": "road"}])
    monkeypatch.setattr(sources, "derive_landcover_from_cadastre",
                        lambda cad: [{"class": "forest"}])
    monkeypatch.setattr(sources, "fetch_vworld_sidewalk",
                        lambda *a, **k: [{"class": "sidewalk"}])
    monkeypatch.setattr(sources, "fetch_vworld_buildings", lambda *a, **k: [])
    monkeypatch.setattr(sources, "fetch_vworld_road", lambda *a, **k: [])
    out = sources._fetch_layers([126.9, 35.1, 126.92, 35.16], "KEY",
                                str(tmp_path / "dem.tif"))
    classes = [it["class"] for it in out["landcover"]]
    assert classes.count("road") == 1          # 실측 도로면 정확히 1회
    assert set(classes) == {"road", "parking", "green", "forest", "sidewalk"}
