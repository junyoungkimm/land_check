from service import sources
from service.blobstore import FilesystemBlobStore


def test_fetch_all_caches_via_store(tmp_path, monkeypatch):
    calls = {"n": 0}

    def fake_fetch(bbox, key, dem_path):
        calls["n"] += 1
        with open(dem_path, "wb") as f:
            f.write(b"DEM")
        return {"buildings": [], "cadastre": [], "landcover": [], "roads": []}

    monkeypatch.setattr(sources, "_fetch_layers", fake_fetch)
    store = FilesystemBlobStore(str(tmp_path / "store"))
    stage = str(tmp_path / "stage1")

    r1 = sources.fetch_all([127.0, 35.0, 127.01, 35.01], "KEY", store, stage)
    assert calls["n"] == 1
    assert open(r1["dem_path"], "rb").read() == b"DEM"      # 로컬 스테이징됨

    stage2 = str(tmp_path / "stage2")
    r2 = sources.fetch_all([127.0, 35.0, 127.01, 35.01], "KEY", store, stage2)
    assert calls["n"] == 1                                   # 2차=캐시 히트, 재fetch 없음
    assert open(r2["dem_path"], "rb").read() == b"DEM"
