from service import sources


def test_fetch_all_caches_and_reuses(tmp_path, monkeypatch):
    """소스 fetch는 소스키 디렉터리에 캐시, 2차 호출은 fetcher 재호출 안 함."""
    calls = {"n": 0}

    def fake_fetchers(bbox, key, dem_path):
        calls["n"] += 1
        open(dem_path, "wb").write(b"DEMBYTES")
        return {"buildings": [{"id": 1}], "cadastre": [], "landcover": [{"class": "road"}],
                "roads": []}

    monkeypatch.setattr(sources, "_fetch_layers", fake_fetchers)
    bbox = [126.9155, 35.1589, 126.9265, 35.1679]
    a = sources.fetch_all(bbox, "KEY", cache_dir=str(tmp_path))
    b = sources.fetch_all(bbox, "KEY", cache_dir=str(tmp_path))
    assert calls["n"] == 1                      # 2차는 캐시 히트
    assert a["buildings"] == b["buildings"] == [{"id": 1}]
    assert a["dem_path"] == b["dem_path"] and open(a["dem_path"], "rb").read() == b"DEMBYTES"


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
