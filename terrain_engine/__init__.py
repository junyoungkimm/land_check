"""terrain_engine — 한국 지형 GeoTIFF + BBox → 3D/CAD 파일 변환 엔진.

스펙: docs/superpowers/specs/2026-07-29-terrain-engine-design.md
"""
from .convert import convert
from .errors import BBoxOutsideDemError, TerrainEngineError
from .types import Options, Report

__all__ = ["convert", "Options", "Report",
           "TerrainEngineError", "BBoxOutsideDemError"]
