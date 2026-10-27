import os
import zipfile

import pytest

from service import pipeline, sources
from service.blobstore import FilesystemBlobStore
from terrain_engine.errors import BBoxOutsideDemError
from tests.conftest import write_synthetic_dem, BBOX, SYN_BUILDINGS, SYN_LANDCOVER


def _inject_synthetic(monkeypatch, tmp_path):
    """_fetch_layers를 합성 DEM+합성 레이어로 교체(오프라인)."""
    def fake(bbox, key, dem_path):
        write_synthetic_dem(dem_path)
        return {"buildings": SYN_BUILDINGS, "cadastre": [],
                "landcover": SYN_LANDCOVER, "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)


def _inject_empty(monkeypatch):
    """새만금처럼 모든 VWorld 레이어가 빈 영역(지형만)."""
    def fake(bbox, key, dem_path):
        write_synthetic_dem(dem_path)
        return {"buildings": [], "cadastre": [], "landcover": [], "roads": []}
    monkeypatch.setattr(sources, "_fetch_layers", fake)


def test_run_job_produces_zip_with_requested_formats(tmp_path, monkeypatch):
    _inject_synthetic(monkeypatch, tmp_path)
    out, _ = pipeline.run_job(
        bbox=list(BBOX), options={"formats": ["obj", "mesh_dxf"], "grid": 60},
        key="KEY", work_dir=str(tmp_path / "job"),
        store=FilesystemBlobStore(str(tmp_path / "store")))
    assert os.path.exists(out) and out.endswith(".zip")
    names = zipfile.ZipFile(out).namelist()
    assert any(n.endswith("terrain.obj") for n in names)
    assert any(n.endswith("terrain_mesh.dxf") for n in names)
    assert not any(n == "dem.tif" for n in names)       # DEM 스테이징물 제외


def test_run_job_deterministic(tmp_path, monkeypatch):
    """같은 입력 → 같은 obj 바이트(정확성 축). zip 내 obj 해시 비교."""
    import hashlib
    _inject_synthetic(monkeypatch, tmp_path)

    def obj_hash(zp):
        z = zipfile.ZipFile(zp)
        name = [n for n in z.namelist() if n.endswith("terrain.obj")][0]
        return hashlib.sha256(z.read(name)).hexdigest()

    a, _ = pipeline.run_job(list(BBOX), {"formats": ["obj"], "grid": 60}, "KEY",
                            str(tmp_path / "a"), FilesystemBlobStore(str(tmp_path / "sa")))
    b, _ = pipeline.run_job(list(BBOX), {"formats": ["obj"], "grid": 60}, "KEY",
                            str(tmp_path / "b"), FilesystemBlobStore(str(tmp_path / "sb")))
    assert obj_hash(a) == obj_hash(b)


def test_run_job_returns_counts_with_content(tmp_path, monkeypatch):
    """run_job -> (zip, counts). 합성 건물/피복 있으면 counts 비어있지 않음."""
    _inject_synthetic(monkeypatch, tmp_path)
    zip_path, counts = pipeline.run_job(
        list(BBOX), {"formats": ["obj"], "grid": 60}, "KEY",
        str(tmp_path / "j"), FilesystemBlobStore(str(tmp_path / "s")))
    assert zip_path.endswith(".zip") and os.path.exists(zip_path)
    assert set(counts) >= {"n_buildings", "n_pavement_polys", "n_parcels"}
    assert counts["n_buildings"] > 0           # SYN_BUILDINGS 있음


def test_run_job_returns_zero_counts_on_empty_region(tmp_path, monkeypatch):
    """빈 영역 → counts 전부 0 (빈 가드 근거)."""
    _inject_empty(monkeypatch)
    _, counts = pipeline.run_job(
        list(BBOX), {"formats": ["obj"], "grid": 60}, "KEY",
        str(tmp_path / "j"), FilesystemBlobStore(str(tmp_path / "s")))
    assert counts["n_buildings"] == 0
    assert counts["n_pavement_polys"] == 0
    assert counts["n_parcels"] == 0


def test_run_job_zip_includes_obj_material_sidecar(tmp_path, monkeypatch):
    """obj는 mtllib material.mtl을 참조 — zip에 mtl이 있어야 다운로드 obj 색 안 빠짐."""
    _inject_synthetic(monkeypatch, tmp_path)
    out, _ = pipeline.run_job(
        list(BBOX), {"formats": ["obj"], "grid": 60}, "KEY",
        str(tmp_path / "job"), FilesystemBlobStore(str(tmp_path / "store")))
    z = zipfile.ZipFile(out)
    names = z.namelist()
    assert any(n.endswith("terrain.obj") for n in names)
    assert any(n.endswith(".mtl") for n in names)           # 사이드카 누락 시 회색 obj
    # obj가 참조하는 mtllib 파일명이 실제로 zip에 들어있어야 함
    obj_name = [n for n in names if n.endswith("terrain.obj")][0]
    mtllib = next((ln.split(maxsplit=1)[1].strip()
                   for ln in z.read(obj_name).decode().splitlines()
                   if ln.startswith("mtllib ")), None)
    assert mtllib is not None and mtllib in names


def test_run_job_fail_fast_outside_dem(tmp_path, monkeypatch):
    """DEM 밖 bbox → BBoxOutsideDemError 전파(조용한 빈 모델 금지)."""
    _inject_synthetic(monkeypatch, tmp_path)
    with pytest.raises(BBoxOutsideDemError):
        pipeline.run_job([120.0, 30.0, 120.01, 30.01], {"formats": ["obj"], "grid": 60},
                         "KEY", str(tmp_path / "f"),
                         FilesystemBlobStore(str(tmp_path / "sf")))
