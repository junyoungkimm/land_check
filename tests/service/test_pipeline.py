import os
import zipfile

import pytest

from service import pipeline, sources
from terrain_engine.errors import BBoxOutsideDemError
from tests.conftest import write_synthetic_dem, BBOX, SYN_BUILDINGS, SYN_LANDCOVER


def _inject_synthetic(monkeypatch, tmp_path):
    """_fetch_layers를 합성 DEM+합성 레이어로 교체(오프라인)."""
    def fake(bbox, key, dem_path):
        write_synthetic_dem(dem_path)
        return {"buildings": SYN_BUILDINGS, "cadastre": [],
                "landcover": SYN_LANDCOVER, "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)


def test_run_job_produces_zip_with_requested_formats(tmp_path, monkeypatch):
    _inject_synthetic(monkeypatch, tmp_path)
    out = pipeline.run_job(
        bbox=list(BBOX), options={"formats": ["obj", "mesh_dxf"], "grid": 60},
        key="KEY", work_dir=str(tmp_path / "job"), cache_dir=str(tmp_path / "cache"))
    assert os.path.exists(out) and out.endswith(".zip")
    names = zipfile.ZipFile(out).namelist()
    assert any(n.endswith("terrain.obj") for n in names)
    assert any(n.endswith("terrain_mesh.dxf") for n in names)


def test_run_job_deterministic(tmp_path, monkeypatch):
    """같은 입력 → 같은 obj 바이트(정확성 축). zip 내 obj 해시 비교."""
    import hashlib
    _inject_synthetic(monkeypatch, tmp_path)

    def obj_hash(zp):
        z = zipfile.ZipFile(zp)
        name = [n for n in z.namelist() if n.endswith("terrain.obj")][0]
        return hashlib.sha256(z.read(name)).hexdigest()

    a = pipeline.run_job(list(BBOX), {"formats": ["obj"], "grid": 60}, "KEY",
                         str(tmp_path / "a"), str(tmp_path / "ca"))
    b = pipeline.run_job(list(BBOX), {"formats": ["obj"], "grid": 60}, "KEY",
                         str(tmp_path / "b"), str(tmp_path / "cb"))
    assert obj_hash(a) == obj_hash(b)


def test_run_job_fail_fast_outside_dem(tmp_path, monkeypatch):
    """DEM 밖 bbox → BBoxOutsideDemError 전파(조용한 빈 모델 금지)."""
    _inject_synthetic(monkeypatch, tmp_path)
    with pytest.raises(BBoxOutsideDemError):
        pipeline.run_job([120.0, 30.0, 120.01, 30.01], {"formats": ["obj"], "grid": 60},
                         "KEY", str(tmp_path / "f"), str(tmp_path / "cf"))
