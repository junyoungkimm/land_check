"""terrain_engine — 한국 지형 GeoTIFF + BBox → 3D/CAD 파일 변환 엔진."""
from .convert import convert
from .errors import BBoxOutsideDemError, TerrainEngineError
from .types import Options, Report

__all__ = ["convert", "Options", "Report",
           "TerrainEngineError", "BBoxOutsideDemError"]
