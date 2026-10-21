# web/scripts/extract_mole_layers.py
"""로고(dothe-logo.png, 투명)에서 두더지 애니 2레이어 추출.
  mole-full : 두더지+흙+반짝임 (오른쪽, "do the" 텍스트 제외) — 애니 뒤 레이어
  mole-dirt : mole-full 하단 흙더미 슬라이스 — 애니 앞 레이어(마스킹용)
실행: .venv/bin/python web/scripts/extract_mole_layers.py"""
import numpy as np
from PIL import Image

SRC = "/Users/junyounh/Desktop/land_check/web/public/dothe-logo.png"
FULL = "/Users/junyounh/Desktop/land_check/web/public/mole-full.png"
DIRT = "/Users/junyounh/Desktop/land_check/web/public/mole-dirt.png"
PREVIEW = "/Users/junyounh/Desktop/land_check/web/scripts/_mole_preview.png"
DIRT_FRAC = 0.45   # 하단 45%를 흙 레이어로 (0.38은 앞발 중간을 가로질러 bob 시 이중선 발생 — 앞발 전체를 흙 레이어에 포함시키려 상향)

im = Image.open(SRC).convert("RGBA")
a = np.asarray(im)
alpha = a[:, :, 3]
ys, xs = np.where(alpha > 20)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
# 두더지는 로고 오른쪽 ~45%. 콘텐츠 폭 기준 오른쪽만.
# (0.55는 "the"의 'e' 글자 일부가 포함됨 — connected-component 분석 결과 'e'가
#  절대좌표 x=768~913까지 뻗어있어 0.60도 여유 부족, 0.62로 상향)
mole_x0 = x0 + int((x1 - x0) * 0.62)
mole = im.crop((mole_x0, y0, x1 + 1, y1 + 1))
# 크롭 후 다시 투명 여백 트림
ma = np.asarray(mole)[:, :, 3]
mys, mxs = np.where(ma > 20)
mole = mole.crop((mxs.min(), mys.min(), mxs.max() + 1, mys.max() + 1))
mole.save(FULL)

W, H = mole.size
dirt_top = int(H * (1 - DIRT_FRAC))
dirt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
dirt.paste(mole.crop((0, dirt_top, W, H)), (0, dirt_top))
dirt.save(DIRT)

# 합성 미리보기: 쉬는 프레임 + 두더지 위로 bob(파는 순간) — paper 배경
paper = Image.new("RGBA", (W, H * 2 + 20), (250, 248, 245, 255))
rest = Image.alpha_composite(Image.new("RGBA", mole.size, (250, 248, 245, 255)), mole)
rest = Image.alpha_composite(rest, dirt)
bob = Image.new("RGBA", mole.size, (250, 248, 245, 255))
up = Image.new("RGBA", mole.size, (0, 0, 0, 0))
up.paste(mole, (0, -int(H * 0.03)), mole)   # 3% 위로 (실제 애니는 소폭 bob)
bob = Image.alpha_composite(bob, up)
bob = Image.alpha_composite(bob, dirt)
paper.paste(rest, (0, 0)); paper.paste(bob, (0, H + 20))
paper.convert("RGB").save(PREVIEW)
print(f"mole-full {mole.size} -> {FULL}")
print(f"mole-dirt dirt_top={dirt_top} -> {DIRT}")
print(f"preview(위=쉼, 아래=bob) -> {PREVIEW}")
