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
