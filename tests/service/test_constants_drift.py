"""CI drift 가드 — web/lib/constants.ts(프론트 미러)가 service/models.py(S1 권위값)와
포맷 목록·자원 상한에서 어긋나면 fail. 포맷 추가/삭제 시 조용한 UI 누락·400을 막는다.

기존 web/lib/constants.test.ts는 TS를 '하드코딩된 TS 복제본'과 비교할 뿐 models.py를
읽지 않아 교차언어 드리프트를 못 잡는다 → 이 테스트가 그 구멍을 메운다.
"""
import re
from pathlib import Path

import pytest

from service.models import ALLOWED_FORMATS, MAX_GRID, MAX_SPAN_DEG

# 파서 단위테스트용 소형 샘플 — FORMAT_OPTIONS 라벨("OBJ"·"SketchUp"·"3d")을 일부러 섞어
# 파서가 FORMAT_KEYS 배열만 격리하는지(오염 차단) 검증한다.
SAMPLE_TS = """
export const FORMAT_KEYS = [
  "obj",
  "stl",
  "skp",
] as const;

export const MAX_SPAN_DEG = 0.2;
export const MAX_GRID = 400;

export const FORMAT_OPTIONS = [
  { value: "obj", label: "OBJ", group: "3d" },
  { value: "skp", label: "SketchUp", group: "3d" },
];
"""


def parse_ts_constants(text):
    """web/lib/constants.ts 텍스트 → {formats:set, span:float, grid:int}.

    FORMAT_KEYS = [...] 배열 블록만 non-greedy로 격리해 그 안의 문자열만 포맷으로
    취급한다(FORMAT_OPTIONS의 라벨/그룹 문자열 오염 차단). 숫자 상수는 `const <이름> =`
    선언에 앵커. 선언을 못 찾으면 ValueError(파일 리팩터로 가드가 조용히 무력화되는 것 방지).
    """
    m = re.search(r"FORMAT_KEYS\s*=\s*\[(.*?)\]", text, re.DOTALL)
    if not m:
        raise ValueError("constants.ts에서 FORMAT_KEYS 배열을 찾지 못함")
    formats = set(re.findall(r"""['"]([^'"]+)['"]""", m.group(1)))

    def _num(name):
        mm = re.search(rf"\bconst\s+{name}\s*=\s*([0-9]+(?:\.[0-9]+)?)", text)
        if not mm:
            raise ValueError(f"constants.ts에서 {name} 선언을 찾지 못함")
        return mm.group(1)

    return {
        "formats": formats,
        "span": float(_num("MAX_SPAN_DEG")),
        "grid": int(_num("MAX_GRID")),
    }


# ── 파서 단위테스트 ──────────────────────────────────────────────────────────

def test_parse_extracts_format_keys():
    assert parse_ts_constants(SAMPLE_TS)["formats"] == {"obj", "stl", "skp"}


def test_parse_extracts_span_and_grid():
    r = parse_ts_constants(SAMPLE_TS)
    assert r["span"] == 0.2
    assert r["grid"] == 400


def test_parse_ignores_format_options_labels():
    """FORMAT_OPTIONS의 라벨/그룹 문자열이 formats에 새지 않는다."""
    formats = parse_ts_constants(SAMPLE_TS)["formats"]
    assert "OBJ" not in formats
    assert "SketchUp" not in formats
    assert "3d" not in formats


def test_parse_missing_format_keys_raises():
    with pytest.raises(ValueError):
        parse_ts_constants("export const MAX_GRID = 400;")


def test_parse_missing_grid_raises():
    with pytest.raises(ValueError):
        parse_ts_constants(
            'export const FORMAT_KEYS = ["obj"] as const;\n'
            "export const MAX_SPAN_DEG = 0.2;"
        )


# ── 실파일 드리프트 가드 ─────────────────────────────────────────────────────

def test_ts_mirror_matches_models_py():
    """web/lib/constants.ts ↔ service/models.py 상수 동일성(포맷·span·grid)."""
    ts_path = Path(__file__).parents[2] / "web" / "lib" / "constants.ts"
    parsed = parse_ts_constants(ts_path.read_text(encoding="utf-8"))
    assert parsed["formats"] == ALLOWED_FORMATS, (
        f"포맷 드리프트 — TS만:{parsed['formats'] - ALLOWED_FORMATS} "
        f"models.py만:{ALLOWED_FORMATS - parsed['formats']}"
    )
    assert parsed["span"] == MAX_SPAN_DEG, f"MAX_SPAN_DEG 드리프트 TS={parsed['span']} py={MAX_SPAN_DEG}"
    assert parsed["grid"] == MAX_GRID, f"MAX_GRID 드리프트 TS={parsed['grid']} py={MAX_GRID}"
