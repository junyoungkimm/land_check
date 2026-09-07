"""클래스별 절차적 재질 텍스처 생성. 스펙 2026-09-02 절차적 텍스처 §2·§3.

FFT 저역통과 백색잡음으로 tileable 타일 생성(순환 경계 → seam 없음).
베이스색은 landcover.CLASSES에서 파생(단일 진실 소스). 순수 함수.
"""
import numpy as np
from PIL import Image

from .landcover import CLASSES

# 클래스별 파라미터 (scale, var, seed) — 한 곳에서 정의해 landcover.CLASSES 확장 시
# 여기만 맞추면 됨. scale=얼룩 주파수(작을수록 큰 얼룩), var=명도 대비 0..1, seed=패턴 시드.
_CLASS_PARAMS = {
    "road":     (3.0, 0.18, 11),
    "parking":  (3.0, 0.20, 22),
    "water":    (8.0, 0.30, 33),
    "green":    (14.0, 0.45, 44),
    "forest":   (20.0, 0.55, 55),
    "sidewalk": (3.0, 0.16, 77),   # 보도 포장(밝은 회색) — 도로와 비슷하나 대비 약하게·별 시드
    "ground":   (8.0, 0.35, 66),
}
_TILE_M = 6.0
_SIZE = 512


def _hex_rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], dtype=float)


def _tileable_noise(size, scale, seed):
    rng = np.random.default_rng(seed)
    white = rng.standard_normal((size, size))
    f = np.fft.fft2(white)
    fy = np.fft.fftfreq(size)[:, None]
    fx = np.fft.fftfreq(size)[None, :]
    freq = np.sqrt(fx ** 2 + fy ** 2)
    envelope = np.exp(-(freq * scale * size / 64.0) ** 2)
    smooth = np.real(np.fft.ifft2(f * envelope))
    return (smooth - smooth.min()) / (np.ptp(smooth) + 1e-9)


def make_texture(cls, size=_SIZE):
    """클래스 → tileable PIL 텍스처. 지원 클래스가 아니면 KeyError."""
    scale, var, seed = _CLASS_PARAMS[cls]
    base = _hex_rgb(CLASSES[cls]["color"])
    n = _tileable_noise(size, scale, seed)
    factor = (1.0 - var / 2) + var * n
    img = np.clip(base[None, None, :] * factor[:, :, None], 0, 255).astype("uint8")
    return Image.fromarray(img)


def planar_uv(vertices):
    """월드좌표 (x,y) → 타일 UV(_TILE_M 주기 반복)."""
    return np.column_stack([vertices[:, 0] / _TILE_M, vertices[:, 1] / _TILE_M])
