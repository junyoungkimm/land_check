"""convert() 오케스트레이터 — 스펙 §1 공개 API.

source → project → mesh → contour → export → validate 순서로 파이프라인 실행.
"""
import os

from . import contour as contour_mod
from . import export as export_mod
from . import mesh as mesh_mod
from . import project as project_mod
from . import source as source_mod
from . import validate as validate_mod
from .types import Report


def convert(dem_source, bbox, options):
    """GeoTIFF + BBox(EPSG:4326) → 3D/CAD 파일 + Report.

    dem_source: GeoTIFF 경로 (CRS 무관)
    bbox: (lon_min, lat_min, lon_max, lat_max)
    options: Options

    Raises:
        BBoxOutsideDemError: BBox가 DEM 범위 밖이거나 유효 데이터가 없을 때 (스펙 §5)
    """
    os.makedirs(options.out_dir, exist_ok=True)
    report = Report()

    # 1. DEM 읽기 + 클리핑
    LO, LA, Z, warns = source_mod.load_dem(dem_source, bbox, grid=options.grid)
    report.warnings.extend(warns)
    grid = Z.shape[0]  # MAX_GRID 클램프 반영

    # 2. belt 자동선택 + 미터 변환
    lon_center = (bbox[0] + bbox[2]) / 2.0
    epsg, _cm, warns = project_mod.pick_belt(lon_center)
    report.warnings.extend(warns)
    report.epsg = epsg
    Xl, Yl, _origin = project_mod.project_to_local(LO.ravel(), LA.ravel(), epsg)

    # 3. 삼각분할 메쉬
    mesh = mesh_mod.build_mesh(Xl, Yl, Z.ravel())
    report.n_points = len(mesh.vertices)
    report.n_triangles = len(mesh.faces)

    # 4. 출력 (formats에 따라 선택적)
    files = export_mod.export_mesh_files(mesh, options.out_dir, options.formats)
    if "contour_dxf" in options.formats:
        contours = contour_mod.extract_contours(
            Xl.reshape(grid, grid), Yl.reshape(grid, grid), Z,
            interval=options.contour_interval, major_every=options.major_every)
        report.n_contours = len(contours)
        files["contour_dxf"] = export_mod.export_contour_dxf(contours, options.out_dir)
    report.files = files

    # 5. 검증
    report.scale_error_pct = validate_mod.scale_error_pct(bbox, Xl, Yl, grid)
    report.unit_ok = validate_mod.unit_check(Xl)
    return report
