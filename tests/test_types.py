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


def test_options_layer_defaults():
    opt = Options(out_dir="/tmp/x")
    assert opt.floor_height == 3.3
    assert opt.default_levels == 3
    assert opt.densify_m == 5.0
    # 기존 formats 기본값 불변 (하위호환 — siteplan은 opt-in)
    assert opt.formats == ("obj", "stl", "mesh_dxf", "contour_dxf")


def test_report_layer_defaults():
    r = Report()
    assert r.n_buildings == 0
    assert r.n_parcels == 0
    assert r.n_buildings_assumed == 0
    assert r.n_triangles == 0  # 지형 삼각형만 — 불변


def test_report_landcover_fields_default():
    r = Report()
    assert r.n_landcover_polys == 0
    assert r.landcover_coverage == 0.0


def test_report_has_pavement_field():
    from terrain_engine.types import Report
    assert Report().n_pavement_polys == 0


def test_options_flat_slabs_default_off():
    from terrain_engine import Options
    assert Options(out_dir="x").flat_slabs is False
