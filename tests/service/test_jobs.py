import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from service import jobs, sources
from tests.conftest import write_synthetic_dem, BBOX, SYN_BUILDINGS, SYN_LANDCOVER


@pytest.fixture
def mgr(tmp_path, monkeypatch):
    def fake(bbox, key, dem_path):
        write_synthetic_dem(dem_path)
        return {"buildings": SYN_BUILDINGS, "cadastre": [],
                "landcover": SYN_LANDCOVER, "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)
    # ThreadPoolExecutor 주입: 같은 프로세스 → monkeypatch 적용(spawn ProcessPool은 안 됨).
    m = jobs.JobManager(base_dir=str(tmp_path), key="KEY",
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
