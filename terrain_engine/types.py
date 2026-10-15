from dataclasses import dataclass, field


@dataclass
class Options:
    """변환 옵션. 스펙 §1의 options 계약."""
    out_dir: str
    grid: int = 60                  # 격자 해상도 (grid x grid 점)
    contour_interval: float = 10.0  # 주곡선 간격(m)
    major_every: int = 5            # N번째마다 계곡선 (10m*5=50m)
    formats: tuple = ("obj", "stl", "mesh_dxf", "contour_dxf")
    floor_height: float = 3.3       # 층고(m) — height 없을 때 levels×floor_height
    default_levels: int = 3         # height·levels 둘 다 없을 때 기본 층수
    densify_m: float = 5.0          # 드레이프 세그먼트 분할 간격(m)
    texture: bool = False           # True=절차적 텍스처 재질(피복 필요), False=단색
    flatten: bool = False           # True=대지 z 평탄화(xy 정확·건물 높이 유지·등고선 억제) — 실무자 height off
    smooth_deg: float = 0.0         # >0=선형 스무딩 각도임계(이하 완만 꺾임만 라운딩·코너 보존). 0=off
    flat_slabs: bool = False        # True=클린 폴리곤 평평 압출 슬래브 3D(드레이프 대신, 평평 전용)
    auto_terrain: bool = False      # True=영역 기복으로 flat(도심)/draped(산) 자동 선택(relief 모듈)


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
    n_buildings: int = 0            # 압출 성공 건물 수
    n_parcels: int = 0             # 지적 필지 수
    n_buildings_assumed: int = 0   # 높이 정보 없어 기본값 쓴 건물 수
    n_landcover_polys: int = 0     # 수용된 피복 폴리곤 수
    landcover_coverage: float = 0.0  # ground 제외 분류된 삼각형 비율(%)
    n_pavement_polys: int = 0        # 드레이프 성공 포장면(도로·주차장) 폴리곤 수
    n_marking_polys: int = 0         # 생성된 차선 마킹 리본 수(v2b)
    n_road_centerlines: int = 0      # 생성된 도로중심선 리본 수
    terrain_mode: str = "draped"     # 적용된 지형 모드 "flat"|"draped" (auto_terrain 또는 명시)
    terrain_tilt_pct: float = 0.0    # auto_terrain 판단 지표: 평면 기울기(%)
    terrain_relief_m: float = 0.0    # auto_terrain 판단 지표: 기복(m)

    @property
    def passed(self) -> bool:
        return self.unit_ok and self.scale_error_pct < 0.1
