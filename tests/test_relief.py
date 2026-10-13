"""지형 기복 분류(relief) 단위 테스트 — 네트워크 무관 합성 데이터.

실데이터 22지역 검증은 poc/verify_autoselect.py 계열(스크래치패드)에 있고,
여기선 알고리즘 계약(평면맞춤 tilt+roughness, 보수 판정, 스파이크 강건성)을 못박는다.
"""
import numpy as np
import pytest

from terrain_engine.relief import classify_relief, decide_mode, relief_metrics


def _grid(n=40, size=1000.0):
    xs = np.linspace(0.0, size, n)
    X, Y = np.meshgrid(xs, xs)
    return X.ravel(), Y.ravel()


def test_flat_terrain_classifies_flat():
    X, Y = _grid()
    Z = np.full(X.size, 50.0)
    m = relief_metrics(Z, X, Y)
    assert m["tilt_pct"] < 1.0 and m["relief_m"] < 1.0
    assert decide_mode(m) == "flat"


def test_uniform_steep_slope_is_draped_via_tilt():
    """균일 20% 비탈 — 매끈(거칠기≈0)하지만 기울기로 draped. tilt가 균일 급경사를 잡는다."""
    X, Y = _grid()
    Z = 0.20 * X
    m = relief_metrics(Z, X, Y)
    assert m["relief_m"] < 1.0        # 완전 평면 → 잔차 ≈ 0
    assert m["tilt_pct"] > 15.0       # 기울기 큼
    assert decide_mode(m) == "draped"


def test_bumpy_terrain_is_draped_via_relief():
    """울퉁불퉁(기복) — 기울기 작아도 거칠기로 draped."""
    X, Y = _grid()
    Z = 50.0 + 40.0 * np.sin(X / 80.0) * np.cos(Y / 80.0)
    m = relief_metrics(Z, X, Y)
    assert m["relief_m"] > 15.0
    assert decide_mode(m) == "draped"


def test_spikes_do_not_flip_flat():
    """terrarium void/건물 아티팩트 극단값이 섞여도 평지는 평지로(로버스트 클립)."""
    X, Y = _grid()
    rng = np.random.default_rng(0)
    Z = np.full(X.size, 50.0) + rng.normal(0, 0.2, X.size)
    Z[10] = 5000.0
    Z[200] = -3000.0
    m = relief_metrics(Z, X, Y)
    assert decide_mode(m) == "flat"


def test_decide_mode_is_conservative():
    assert decide_mode({"tilt_pct": 1.0, "relief_m": 30.0}) == "draped"   # 거칠기만 높아도
    assert decide_mode({"tilt_pct": 30.0, "relief_m": 1.0}) == "draped"   # 기울기만 높아도
    assert decide_mode({"tilt_pct": 1.0, "relief_m": 1.0}) == "flat"      # 둘 다 낮아야


def test_custom_thresholds():
    m = {"tilt_pct": 8.0, "relief_m": 8.0}
    assert decide_mode(m, tilt_max=12.0, relief_max=12.0) == "flat"
    assert decide_mode(m, tilt_max=5.0, relief_max=12.0) == "draped"


def test_length_mismatch_raises():
    with pytest.raises(ValueError):
        relief_metrics(np.zeros(10), np.zeros(10), np.zeros(9))


def test_classify_relief_returns_mode_and_metrics():
    X, Y = _grid()
    mode, m = classify_relief(np.full(X.size, 30.0), X, Y)
    assert mode == "flat"
    assert "tilt_pct" in m and "relief_m" in m


def test_accepts_2d_elevation_grid():
    """Z가 2D (g,g)여도 동작 — convert가 Z.reshape(grid,grid)를 쓰므로."""
    n = 40
    xs = np.linspace(0.0, 1000.0, n)
    X, Y = np.meshgrid(xs, xs)
    Z2d = np.full((n, n), 50.0)
    m = relief_metrics(Z2d, X, Y)
    assert decide_mode(m) == "flat"


# --- 적대적 검증(워크플로)이 잡은 버그 회귀 테스트 ---

def test_nan_in_elevation_is_handled():
    """DEM에 NaN이 섞여도 크래시/조용한 draped 없이 — 비유한 드롭 후 평지 유지."""
    X, Y = _grid()
    Z = np.full(X.size, 50.0)
    Z[5] = np.nan
    Z[7] = np.nan
    assert decide_mode(relief_metrics(Z, X, Y)) == "flat"


def test_nan_in_coords_is_handled():
    """투영 좌표에 NaN이 있어도 LinAlgError 크래시 없이 처리."""
    X, Y = _grid()
    X = X.copy()
    X[3] = np.nan
    assert decide_mode(relief_metrics(np.full(X.size, 50.0), X, Y)) == "flat"


def test_degenerate_constant_axis_flat_stays_flat():
    """1행 트랜섹트(Y 상수)의 평탄 지형 → 센터링으로 tilt≈0 → flat (퇴화 기하 폭주 버그 회귀)."""
    x = np.linspace(0.0, 1000.0, 50)
    y = np.full(50, 37.0)       # Y 상수 (rank-deficient)
    z = np.full(50, 100.0)
    mode, m = classify_relief(z, x, y)
    assert m["tilt_pct"] < 1.0
    assert mode == "flat"


def test_gross_void_in_flat_majority_not_crushed():
    """평지 과반 + terrarium void(절대범위 밖) → void 제거되고 평지 유지 (CRITICAL 회귀)."""
    X, Y = _grid()
    Z = np.full(X.size, 50.0)
    Z[::50] = -9000.0           # 산발 void ~2%
    assert decide_mode(relief_metrics(Z, X, Y)) == "flat"


def test_too_few_points_raises():
    with pytest.raises(ValueError):
        relief_metrics(np.zeros(2), np.zeros(2), np.zeros(2))


def test_empty_input_raises():
    with pytest.raises(ValueError):
        relief_metrics(np.array([]), np.array([]), np.array([]))
