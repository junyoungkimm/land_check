"""Gemini 생성 두더지 GIF → 투명 애니 WebP(로더 에셋 public/mole-dig.webp).

원본: Gemini 이미지 생성 GIF(640x360, 30프레임). 내보내기 시 '투명 표시용
체커보드'가 불투명 픽셀로 구워져 들어옴(진짜 알파 아님). 이 스크립트가 프레임별로
'테두리에서 연결된 밝은 배경'을 flood-fill로 키아웃 → 두더지 안쪽 크림색은 어두운
외곽선에 둘러싸여 보호됨 → 투명 WebP. (원본 GIF는 raw 자산이라 repo 미포함; 로컬 경로 참조.)

실행: .venv/bin/python web/scripts/key_mole_gif.py
"""
import os
import numpy as np
from PIL import Image, ImageSequence
from scipy import ndimage

SRC = os.path.expanduser("~/Downloads/Gemini_Generated_Gif_cnaryrcnaryrcnar.gif")
DST = os.path.join(os.path.dirname(__file__), "..", "public", "mole-dig.webp")
THR = 150  # min(R,G,B) > THR 를 '밝은 배경'으로 — 체커보드는 밝고 두더지는 어두움

im = Image.open(SRC)
struct = np.ones((3, 3), bool)  # 8-이웃 연결
frames = []
for fr in ImageSequence.Iterator(im):
    a = np.asarray(fr.convert("RGBA")).copy()
    light = a[:, :, :3].min(axis=2) > THR
    lbl, _ = ndimage.label(light, structure=struct)
    border = set(np.unique(np.concatenate([lbl[0], lbl[-1], lbl[:, 0], lbl[:, -1]]))) - {0}
    bg = np.isin(lbl, list(border))            # 테두리에 연결된 밝은 영역 = 배경
    a[:, :, 3] = np.where(bg, 0, 255).astype("uint8")
    frames.append(Image.fromarray(a))

frames[0].save(DST, save_all=True, append_images=frames[1:],
               duration=im.info.get("duration", 100), loop=0,
               format="WEBP", quality=82, method=6, disposal=2)
print(f"{len(frames)} frames -> {os.path.abspath(DST)}")
