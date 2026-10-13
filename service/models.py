"""요청/응답 모델 + 입력 검증. pydantic v2. (Python 3.9 — typing.List/Optional 사용)"""
from typing import List, Optional

from pydantic import BaseModel, field_validator, model_validator

# 엔진 Options.formats 허용값(terrain_engine) — 미지원 포맷은 거부.
# ⚠️ 동기화: 프론트 web/lib/constants.ts(FORMAT_KEYS/MAX_SPAN_DEG/MAX_GRID)와 반드시 일치.
#    이 목록/상한 변경 시 constants.ts도 같이 고칠 것.
#    가드: tests/service/test_constants_drift.py (불일치 시 pytest fail).
ALLOWED_FORMATS = {
    "obj", "stl", "mesh_dxf", "contour_dxf", "siteplan_dxf",
    "colorplan_dxf", "skp", "fbx", "3ds",
}

# 자원 상한 — HTTP 노출 서비스 보호(속도·정확성 원칙). 대상지 단위 모델러라
# 전국급 과대요청은 OOM/디스크폭주/수시간 잡 → fail-fast로 400 거부.
MAX_SPAN_DEG = 0.2   # bbox 한 변 최대 ~0.2도(≈20km). 계림동 데모는 ~0.01도.
MAX_GRID = 400       # 격자 상한(400²=16만 정점). 실사용 200.


class JobRequest(BaseModel):
    bbox: List[float]          # [west, south, east, north] EPSG:4326
    options: dict

    @field_validator("bbox")
    @classmethod
    def _bbox_len(cls, v):
        if len(v) != 4:
            raise ValueError("bbox must be [west, south, east, north]")
        return v

    @model_validator(mode="after")
    def _check(self):
        w, s, e, n = self.bbox
        if not (w < e and s < n):
            raise ValueError("bbox min must be < max (west<east, south<north)")
        if (e - w) > MAX_SPAN_DEG or (n - s) > MAX_SPAN_DEG:   # 자원 상한
            raise ValueError(f"bbox too large (max {MAX_SPAN_DEG}° per side ≈ 20km)")
        grid = self.options.get("grid")
        if grid is not None and not (2 <= int(grid) <= MAX_GRID):
            raise ValueError(f"grid must be between 2 and {MAX_GRID}")
        fmts = self.options.get("formats")
        if not fmts:
            raise ValueError("options.formats must be a non-empty list")
        bad = set(fmts) - ALLOWED_FORMATS
        if bad:
            raise ValueError(f"unsupported formats: {sorted(bad)}")
        return self


# 빈 결과 판정 — 건물·포장(도로/주차)·지적이 모두 0이면 사용자가 빈 땅/바다를 선택한 것.
# (지형만 있는 경우도 우리 핵심 콘텐츠=VWorld 레이어가 없으니 '데이터 없음'으로 안내.)
# 단일 진실 소스: pipeline·app 양쪽이 이 함수로만 판정.
_CONTENT_KEYS = ("n_buildings", "n_pavement_polys", "n_parcels")


def is_empty_result(counts) -> bool:
    return all(int(counts.get(k, 0)) == 0 for k in _CONTENT_KEYS)


# 희박/과소 판정 — 비어있진 않지만 건물이 너무 적으면(과소 선택) 모델이 '휑'해 보인다.
# 비차단 안내용(결과는 정상 전달). 임계값은 보정 가능(docs/TODO A5 인접).
SPARSE_BUILDING_THRESHOLD = 8


def is_sparse_result(counts) -> bool:
    if is_empty_result(counts):
        return False                 # 완전 빈 영역은 empty 가드가 담당(이중 안내 방지)
    return int(counts.get("n_buildings", 0)) < SPARSE_BUILDING_THRESHOLD


class JobStatus(BaseModel):
    job_id: str
    status: str                # queued | running | done | failed
    error: Optional[str] = None
    # 완료(done) 시에만 채워짐 — 웹이 빈 영역 안내를 띄울 근거.
    empty: Optional[bool] = None
    sparse: Optional[bool] = None       # 건물 소수(과소 선택) — 비차단 "더 넓게" 안내 근거
    n_buildings: Optional[int] = None
    n_pavement_polys: Optional[int] = None
    n_parcels: Optional[int] = None
    # 자동 지형선택 결과 — 웹이 "이 영역=flat/draped 판단" 표시 + override 근거.
    terrain_mode: Optional[str] = None          # "flat" | "draped"
    terrain_tilt_pct: Optional[float] = None
    terrain_relief_m: Optional[float] = None
