"""지형 기복 분류 — 선택 영역이 '평평'(flat_slabs 적합)인지 '지형 필요'(드레이프)인지 자동 판단.

실무자 피드백 = "산일 때는 지형, 빌딩숲(도심)일 때는 평평." = 드레이프 vs flat_slabs 자동 선택.

방법(평면 추세 제거 = Local Relief Model, 지형계측 정석):
    DEM 고도에 최적 평면 Z=aX+bY+c 를 최소제곱으로 맞춘 뒤
      tilt_pct  = √(a²+b²)·100   — 평면의 기울기(%). 균일 급경사(작은 산 조각)를 잡는다.
      relief_m  = 1.4826·MAD(잔차)  — 평면 제거 후 로버스트 기복(m). 울퉁불퉁·구릉을 잡는다.
    FLAT ⟺ tilt_pct ≤ TILT_MAX_PCT AND relief_m ≤ RELIEF_MAX_M (보수: 둘 다). 아니면 DRAPED.

검증(poc/verify_relief.py, 실 terrarium 22지역 + 워크플로 적대적 28지역): 명확 오분류 0,
분리 bimodal(flat tilt≤5.8%/relief≤9.76m ↔ steep tilt≥13.3%/relief≥43.85m). 임계는 그 간극에 위치.
평면맞춤은 국소 노이즈(30m DEM 건물 아티팩트·강/해안 가장자리)에 강건 → 토지-과반 bbox는 물 마스킹 불필요.

강건화(적대적 검증 반영):
  - void/극단 아티팩트: 한국 지형 실범위 밖 절대 제거([-500,4000]m) + (분포에 스프레드 있을 때만)
    8σ gross-outlier 제거. 평지 과반이면 MAD≈0 → 상대 제거를 생략해 '진짜 지형 뭉갬'을 방지.
  - 좌표 센터링: 퇴화 기하(1행/상수축/극단 종횡비)에서 tilt 폭주 방지 + lstsq 수치안정.
  - 비유한(NaN/inf) 셀은 (x,y,z) 함께 드롭. 유한 셀 3개 미만이면 ValueError.

한계(알려진, v1): bbox의 과반이 '물/한 레벨'이고 지형이 소수이면 MAD가 소수 지형을 놓쳐 flat로 기울 수
있음(예: 대부분 바다인 해안 bbox). → 빈영역 가드가 대부분 걸러내고, 호출측이 판정 모드를 노출+수동
override 제공(실무자 "완벽 안 해도 됨"). 보수 원칙상 애매하면 DRAPED(지형 보존). v1.1 후보=물 마스킹.
"""
import numpy as np

TILT_MAX_PCT = 12.0     # 평면 기울기 임계(%) — 8% '완경사' 위, 15%/25% '개발제한' 아래(site-grading)
RELIEF_MAX_M = 11.0     # 잔차 기복 임계(m) — flat 최대 9.76m ↔ steep 최소 43.85m 간극 중앙(11.46) 약간 아래(보수)

# 한국 지형 실고도 범위(절대) — 밖은 terrarium void/바다 nodata로 간주. 한라산 1947m << 4000, 육지 >-500.
_Z_MIN, _Z_MAX = -500.0, 4000.0


def _robust_clean(x, y, z):
    """비유한·절대범위밖(void) 제거 + 스프레드 있을 때만 8σ gross-outlier 제거. (x,y,z) 대응 유지.

    평지 과반이면 MAD≈0이라 상대(σ) 제거를 생략한다 — 그래야 소수 급경사(진짜 지형)를 안 뭉갠다.
    (적대적 검증 CRITICAL: 과거엔 MAD-선별 부분집합으로 클립 경계를 잡아 평지 과반 시 지형이 뭉개졌음.)
    """
    keep = (np.isfinite(x) & np.isfinite(y) & np.isfinite(z)
            & (z > _Z_MIN) & (z < _Z_MAX))
    x, y, z = x[keep], y[keep], z[keep]
    if z.size >= 3:
        med = np.median(z)
        mad = np.median(np.abs(z - med))
        if mad > 1e-6:
            m = np.abs(z - med) <= 8.0 * 1.4826 * mad
            if m.sum() >= 3:
                x, y, z = x[m], y[m], z[m]
    return x, y, z


def relief_metrics(Z, Xl, Yl):
    """DEM 고도 Z + 미터 평면좌표 Xl,Yl → {"tilt_pct", "relief_m"}.

    Z: 2D (g,g) 또는 1D. Xl,Yl: Z와 같은 셀 수(1D ravel 허용, 미터 단위).
    Raises: ValueError — 세 배열 길이 불일치, 또는 유한·유효 셀 3개 미만.
    """
    z = np.asarray(Z, dtype=float).ravel()
    x = np.asarray(Xl, dtype=float).ravel()
    y = np.asarray(Yl, dtype=float).ravel()
    if not (x.size == y.size == z.size):
        raise ValueError(f"Z/Xl/Yl 셀 수 불일치: Z={z.size} Xl={x.size} Yl={y.size}")
    x, y, z = _robust_clean(x, y, z)
    if z.size < 3:
        raise ValueError("relief_metrics: 유한·유효 셀 3개 미만 — 분류 불가")
    lo, hi = np.percentile(z, [0.5, 99.5])     # 잔여 극단값 완만 클램프
    z = np.clip(z, lo, hi)
    x = x - x.mean()                           # 센터링: 퇴화축 tilt 폭주 방지 + 수치안정
    y = y - y.mean()
    A = np.c_[x, y, np.ones(z.size)]
    coef, *_ = np.linalg.lstsq(A, z, rcond=None)
    resid = z - A @ coef
    tilt_pct = float(np.hypot(coef[0], coef[1]) * 100.0)
    relief_m = float(1.4826 * np.median(np.abs(resid - np.median(resid))))
    return {"tilt_pct": tilt_pct, "relief_m": relief_m}


def decide_mode(metrics, tilt_max=TILT_MAX_PCT, relief_max=RELIEF_MAX_M):
    """relief_metrics 결과 → "flat" | "draped". 보수: 둘 다 임계 이하여야 flat."""
    is_flat = metrics["tilt_pct"] <= tilt_max and metrics["relief_m"] <= relief_max
    return "flat" if is_flat else "draped"


def classify_relief(Z, Xl, Yl, tilt_max=TILT_MAX_PCT, relief_max=RELIEF_MAX_M):
    """편의 함수: 지표 계산 + 판정 → (mode, metrics)."""
    m = relief_metrics(Z, Xl, Yl)
    return decide_mode(m, tilt_max, relief_max), m
