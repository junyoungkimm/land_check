import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from service import sources
from service.app import create_app
from tests.conftest import write_synthetic_dem, BBOX, SYN_BUILDINGS, SYN_LANDCOVER


@pytest.fixture
def client(tmp_path, monkeypatch):
    def fake(bbox, key, dem_path):
        write_synthetic_dem(dem_path)
        return {"buildings": SYN_BUILDINGS, "cadastre": [],
                "landcover": SYN_LANDCOVER, "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)
    app = create_app(base_dir=str(tmp_path), key="KEY",
                     executor=ThreadPoolExecutor(max_workers=2))
    with TestClient(app) as c:
        yield c


@pytest.fixture
def empty_client(tmp_path, monkeypatch):
    """새만금처럼 모든 레이어 빈 영역."""
    def fake(bbox, key, dem_path):
        write_synthetic_dem(dem_path)
        return {"buildings": [], "cadastre": [], "landcover": [], "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)
    app = create_app(base_dir=str(tmp_path), key="KEY",
                     executor=ThreadPoolExecutor(max_workers=2))
    with TestClient(app) as c:
        yield c


def _run(client, bbox, formats=("obj",)):
    r = client.post("/jobs", json={"bbox": bbox,
                                   "options": {"formats": list(formats), "grid": 60}})
    assert r.status_code == 202, r.text
    jid = r.json()["job_id"]
    for _ in range(300):
        s = client.get(f"/jobs/{jid}").json()
        if s["status"] in ("done", "failed"):
            return jid, s
        time.sleep(0.2)
    raise AssertionError("timeout")


def test_post_and_download(client):
    jid, s = _run(client, list(BBOX))
    assert s["status"] == "done"
    r = client.get(f"/jobs/{jid}/result")
    assert r.status_code == 200
    assert r.content[:2] == b"PK"            # zip 매직


def test_normal_region_not_flagged_empty(client):
    _, s = _run(client, list(BBOX))
    assert s["empty"] is False
    assert s["n_buildings"] > 0


def test_empty_region_flagged_empty(empty_client):
    """빈 영역 → status.empty=True (웹이 '데이터 없음' 안내 근거)."""
    _, s = _run(empty_client, list(BBOX))
    assert s["status"] == "done"
    assert s["empty"] is True
    assert s["n_buildings"] == 0


def test_bad_format_400(client):
    r = client.post("/jobs", json={"bbox": list(BBOX),
                                   "options": {"formats": ["dwg"]}})
    assert r.status_code == 400


def test_result_before_done_409(client):
    r = client.post("/jobs", json={"bbox": list(BBOX),
                                   "options": {"formats": ["obj"], "grid": 60}})
    jid = r.json()["job_id"]
    got = client.get(f"/jobs/{jid}/result")
    assert got.status_code in (409, 200)     # 아주 빠르면 done일 수 있음


def test_unknown_job_404(client):
    assert client.get("/jobs/nope").status_code == 404


def test_auto_terrain_mode_in_status(client):
    """auto_terrain 요청 → JobStatus.terrain_mode 노출(client=언덕 DEM → draped)."""
    r = client.post("/jobs", json={"bbox": list(BBOX),
                                   "options": {"formats": ["obj"], "grid": 60,
                                               "auto_terrain": True}})
    jid = r.json()["job_id"]
    s = None
    for _ in range(300):
        s = client.get(f"/jobs/{jid}").json()
        if s["status"] in ("done", "failed"):
            break
        time.sleep(0.2)
    assert s["status"] == "done", s
    assert s["terrain_mode"] == "draped"
