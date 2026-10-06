"""OG(Open Graph) 공유 이미지 생성 — web/public/og.png (1200×630).

쇼케이스 3D 렌더(저작권-클린, poc/render_showcase.py 산출)를 재활용해 브랜드
소셜 카드 생성. 한글은 AppleSDGothicNeo(macOS). 실행: .venv/bin/python poc/render_og.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
PAPER = (250, 248, 245)
INK = (33, 28, 23)
ACCENT = (177, 92, 54)
ACCENT_STRONG = (156, 79, 46)
MUTED = (107, 95, 82)
FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
RENDER = "web/public/showcase/model-3d.png"
OUT = "web/public/og.png"


def font(size, bold=False):
    if bold:
        for idx in (6, 5, 7, 2):   # SemiBold/Bold 계열 추정 인덱스
            try:
                return ImageFont.truetype(FONT, size, index=idx)
            except Exception:
                pass
    return ImageFont.truetype(FONT, size, index=0)


def main():
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # 상단 브랜드 바
    d.rectangle([0, 0, W, 8], fill=ACCENT)

    # 우측: 3D 렌더 (투명 배경 → 페이퍼 위 합성)
    if os.path.exists(RENDER):
        r = Image.open(RENDER).convert("RGBA")
        box_w, box_h = 560, 470
        scale = min(box_w / r.width, box_h / r.height)
        r = r.resize((int(r.width * scale), int(r.height * scale)), Image.LANCZOS)
        rx = 1200 - 56 - r.width + (box_w - r.width) // 2
        ry = (H - r.height) // 2 + 10
        img.paste(r, (max(620, rx), ry), r)

    # 좌측: 텍스트
    x = 72
    d.text((x, 150), "land_check", font=font(66, bold=True), fill=INK)
    d.text((x, 240), "한국 지형을 3D·CAD 모델로", font=font(44, bold=True), fill=ACCENT_STRONG)
    sub = "지도에서 영역을 그리면 국가 공인 데이터로\n지형·건물·도로·인도를 3D·CAD로 변환"
    d.multiline_text((x, 320), sub, font=font(25), fill=MUTED, spacing=12)
    d.text((x, 540), "VWorld 공개데이터 + 개방 고도데이터", font=font(19), fill=MUTED)

    img.save(OUT, optimize=True)
    print(f"  {OUT} ({os.path.getsize(OUT) / 1e3:.0f} KB, {W}×{H})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
