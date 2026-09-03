"""클래스별 절차적 재질 텍스처 생성. 스펙 2026-09-02 절차적 텍스처 §2·§3.

FFT 저역통과 백색잡음으로 tileable 타일 생성(순환 경계 → seam 없음).
베이스색은 landcover.CLASSES에서 파생(단일 진실 소스). 순수 함수.
"""
import numpy as np
from PIL import Image

from .landcover import CLASSES

# 클래스별 파라미터 — scale(얼룩 주파수, 작을수록 큰 얼룩), var(명도 대비 0..1), seed
_CLASS_SCALE = {"road": 3.0, "parking": 3.0, "water": 8.0,
                "green": 14.0, "forest": 20.0, "ground": 8.0}
_CLASS_VAR = {"road": 0.18, "parking": 0.20, "water": 0.30,
              "green": 0.45, "forest": 0.55, "ground": 0.35}
_CLASS_SEED = {"road": 11, "parking": 22, "water": 33,
               "green": 44, "forest": 55, "ground": 66}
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
    """클래스 → tileable PIL 텍스처. cls가 CLASSES에 없으면 KeyError."""
    base = _hex_rgb(CLASSES[cls]["color"])
    n = _tileable_noise(size, _CLASS_SCALE[cls], _CLASS_SEED[cls])
    var = _CLASS_VAR[cls]
    factor = (1.0 - var / 2) + var * n
    img = np.clip(base[None, None, :] * factor[:, :, None], 0, 255).astype("uint8")
    return Image.fromarray(img)


def planar_uv(vertices):
    """월드좌표 (x,y) → 타일 UV(_TILE_M 주기 반복)."""
    return np.column_stack([vertices[:, 0] / _TILE_M, vertices[:, 1] / _TILE_M])
