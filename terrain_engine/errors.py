class TerrainEngineError(Exception):
    """엔진 공통 예외."""


class BBoxOutsideDemError(TerrainEngineError):
    """BBox가 DEM 범위 밖이거나 유효 데이터가 없음."""
