"""요청/응답 모델 + 입력 검증. pydantic v2. (Python 3.9 — typing.List/Optional 사용)"""
from typing import List, Optional

from pydantic import BaseModel, field_validator, model_validator

# 엔진 Options.formats 허용값(terrain_engine) — 미지원 포맷은 거부.
ALLOWED_FORMATS = {
    "obj", "stl", "mesh_dxf", "contour_dxf", "siteplan_dxf",
    "colorplan_dxf", "skp", "fbx", "3ds",
}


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
        fmts = self.options.get("formats")
        if not fmts:
            raise ValueError("options.formats must be a non-empty list")
        bad = set(fmts) - ALLOWED_FORMATS
        if bad:
            raise ValueError(f"unsupported formats: {sorted(bad)}")
        return self


class JobStatus(BaseModel):
    job_id: str
    status: str                # queued | running | done | failed
    error: Optional[str] = None
