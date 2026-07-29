from terrain_engine.errors import TerrainEngineError, BBoxOutsideDemError
from terrain_engine.types import Options, Report


def test_bbox_error_is_engine_error():
    assert issubclass(BBoxOutsideDemError, TerrainEngineError)


def test_options_defaults():
    opt = Options(out_dir="/tmp/x")
    assert opt.grid == 60
    assert opt.contour_interval == 10.0
    assert opt.major_every == 5
    assert opt.formats == ("obj", "stl", "mesh_dxf", "contour_dxf")


def test_report_defaults_and_passed():
    r = Report()
    assert r.warnings == [] and r.files == {}
    assert r.passed is False  # unit_ok=False
    r.unit_ok = True
    r.scale_error_pct = 0.05
    assert r.passed is True
    r.scale_error_pct = 0.2
    assert r.passed is False
