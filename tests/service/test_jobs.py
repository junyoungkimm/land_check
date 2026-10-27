import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from service import jobs, sources
from service.blobstore import FilesystemBlobStore
from tests.conftest import (write_flat_dem, write_synthetic_dem,
                            BBOX, SYN_BUILDINGS, SYN_LANDCOVER)


@pytest.fixture
def mgr(tmp_path, monkeypatch):
    def fake(bbox, key, dem_path):
        write_synthetic_dem(dem_path)
        return {"buildings": SYN_BUILDINGS, "cadastre": [],
                "landcover": SYN_LANDCOVER, "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)
    # ThreadPoolExecutor 주입: 같은 프로세스 → monkeypatch 적용(spawn ProcessPool은 안 됨).
    m = jobs.JobManager(base_dir=str(tmp_path), key="KEY",
                        store=FilesystemBlobStore(str(tmp_path / "store")),
                        executor=ThreadPoolExecutor(max_workers=2))
    yield m
    m.shutdown()


@pytest.fixture
def empty_mgr(tmp_path, monkeypatch):
    """새만금처럼 모든 레이어 빈 영역."""
    def fake(bbox, key, dem_path):
        write_synthetic_dem(dem_path)
        return {"buildings": [], "cadastre": [], "landcover": [], "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)
    m = jobs.JobManager(base_dir=str(tmp_path), key="KEY",
                        store=FilesystemBlobStore(str(tmp_path / "store")),
                        executor=ThreadPoolExecutor(max_workers=2))
    yield m
    m.shutdown()


def _wait(mgr, jid, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = mgr.status(jid)
        if st["status"] in ("done", "failed"):
            return st
        time.sleep(0.2)
    raise AssertionError("timeout")


def test_job_lifecycle_done_and_result(mgr):
    jid = mgr.submit(list(BBOX), {"formats": ["obj"], "grid": 60})
    st = _wait(mgr, jid)
    assert st["status"] == "done"
    rp = mgr.result_path(jid)
    assert rp.endswith(".zip")


def test_job_failed_on_outside_dem(mgr):
    jid = mgr.submit([120.0, 30.0, 120.01, 30.01], {"formats": ["obj"], "grid": 60})
    st = _wait(mgr, jid)
    assert st["status"] == "failed" and st["error"]


def test_result_cache_hit_returns_done_immediately(mgr):
    req = (list(BBOX), {"formats": ["obj"], "grid": 60})
    jid1 = mgr.submit(*req)
    _wait(mgr, jid1)
    jid2 = mgr.submit(*req)                       # 동일 요청 → 결과 캐시
    assert mgr.status(jid2)["status"] == "done"   # 즉시 done(실행 안 함)


def test_status_includes_counts_when_done(mgr):
    jid = mgr.submit(list(BBOX), {"formats": ["obj"], "grid": 60})
    st = _wait(mgr, jid)
    assert st["counts"]["n_buildings"] > 0        # SYN_BUILDINGS 있음


def test_empty_region_counts_all_zero(empty_mgr):
    jid = empty_mgr.submit(list(BBOX), {"formats": ["obj"], "grid": 60})
    st = _wait(empty_mgr, jid)
    c = st["counts"]
    assert c["n_buildings"] == 0 and c["n_pavement_polys"] == 0 and c["n_parcels"] == 0


def test_cache_hit_preserves_counts(mgr):
    """캐시 히트도 counts 유지(사이드카) — 재선택 시 가드가 사라지면 안 됨."""
    req = (list(BBOX), {"formats": ["obj"], "grid": 60})
    _wait(mgr, mgr.submit(*req))
    jid2 = mgr.submit(*req)                        # 캐시 히트(즉시 done)
    assert mgr.status(jid2)["counts"]["n_buildings"] > 0


# --- 자동 지형선택(auto_terrain) 서비스 배선 ---

@pytest.fixture
def flat_mgr(tmp_path, monkeypatch):
    """평지 DEM — auto_terrain flat 판정용."""
    def fake(bbox, key, dem_path):
        write_flat_dem(dem_path)
        return {"buildings": SYN_BUILDINGS, "cadastre": [],
                "landcover": SYN_LANDCOVER, "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)
    m = jobs.JobManager(base_dir=str(tmp_path), key="KEY",
                        store=FilesystemBlobStore(str(tmp_path / "store")),
                        executor=ThreadPoolExecutor(max_workers=2))
    yield m
    m.shutdown()


def test_auto_terrain_hilly_returns_draped(mgr):
    """언덕 DEM + auto_terrain → counts.terrain_mode='draped' (ProcessPool 경계 넘어 전달)."""
    jid = mgr.submit(list(BBOX), {"formats": ["obj"], "grid": 60, "auto_terrain": True})
    st = _wait(mgr, jid)
    assert st["counts"]["terrain_mode"] == "draped"
    assert st["counts"]["terrain_relief_m"] > 1.0


def test_auto_terrain_flat_returns_flat(flat_mgr):
    """평지 DEM + auto_terrain → counts.terrain_mode='flat'."""
    jid = flat_mgr.submit(list(BBOX), {"formats": ["obj"], "grid": 60, "auto_terrain": True})
    st = _wait(flat_mgr, jid)
    assert st["counts"]["terrain_mode"] == "flat"


def test_terrain_mode_recorded_without_auto(mgr):
    """auto_terrain 미지정이어도 모드 기록(기본 draped)."""
    jid = mgr.submit(list(BBOX), {"formats": ["obj"], "grid": 60})
    st = _wait(mgr, jid)
    assert st["counts"]["terrain_mode"] == "draped"
