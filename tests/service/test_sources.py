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
