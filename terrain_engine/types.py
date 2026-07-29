from dataclasses import dataclass, field


@dataclass
class Options:
    """변환 옵션. 스펙 §1의 options 계약."""
    out_dir: str
    grid: int = 60                  # 격자 해상도 (grid x grid 점)
    contour_interval: float = 10.0  # 주곡선 간격(m)
    major_every: int = 5            # N번째마다 계곡선 (10m*5=50m)
    formats: tuple = ("obj", "stl", "mesh_dxf", "contour_dxf")


@dataclass
class Report:
    """변환 결과 리포트. 스펙 §1의 반환 계약."""
    n_points: int = 0
    n_triangles: int = 0
    n_contours: int = 0
    epsg: int = 0
    scale_error_pct: float = 0.0
    unit_ok: bool = False
    files: dict = field(default_factory=dict)      # {"obj": path, ...}
    warnings: list = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.unit_ok and self.scale_error_pct < 0.1
