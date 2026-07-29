import os

import ezdxf
import pytest
import trimesh
from terrain_engine import BBoxOutsideDemError, Options, Report, convert
from tests.conftest import BBOX


def test_convert_end_to_end(synthetic_dem, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=40)
    report = convert(synthetic_dem, BBOX, opt)

    assert isinstance(report, Report)
    # Report 수치 (스펙 §1 반환 계약)
    assert report.n_points == 40 * 40
    assert report.n_triangles > 0
    assert report.n_contours > 0
    assert report.epsg == 5186          # 남산 → 중부 belt
    assert report.scale_error_pct < 0.1
    assert report.unit_ok is True
    assert report.passed is True
    assert report.warnings == []

    # 4개 파일 생성 + 재로드 무결성 (스펙 §4)
    assert set(report.files) == {"obj", "stl", "mesh_dxf", "contour_dxf"}
    for p in report.files.values():
        assert os.path.exists(p)
    assert len(trimesh.load(report.files["obj"]).faces) == report.n_triangles
    assert len(trimesh.load(report.files["stl"]).faces) == report.n_triangles
    mdoc = ezdxf.readfile(report.files["mesh_dxf"])
    assert mdoc.header["$INSUNITS"] == 6
    cdoc = ezdxf.readfile(report.files["contour_dxf"])
    polys = [e for e in cdoc.modelspace() if e.dxftype() == "LWPOLYLINE"]
    assert len(polys) == report.n_contours


def test_convert_formats_subset_skips_contour(synthetic_dem, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=30, formats=("obj", "stl"))
    report = convert(synthetic_dem, BBOX, opt)
    assert set(report.files) == {"obj", "stl"}
    assert report.n_contours == 0


def test_convert_collects_source_warnings(synthetic_dem_with_hole, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=30)
    report = convert(synthetic_dem_with_hole, BBOX, opt)
    assert report.passed is True
    assert any("NoData" in w for w in report.warnings)


def test_convert_bbox_outside_dem_raises(synthetic_dem, tmp_path):
    opt = Options(out_dir=str(tmp_path), grid=20)
    with pytest.raises(BBoxOutsideDemError):
        convert(synthetic_dem, (10.0, 10.0, 10.01, 10.01), opt)
