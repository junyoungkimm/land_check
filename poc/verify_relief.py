"""지형 기복 자동선택(terrain_engine.relief) 실데이터 회귀 verify.

실 terrarium DEM 22지역을 production 모듈로 분류 → 라벨과 대조.
게이트: 명확 오분류(flat/steep) 0. (mixed는 경계라 어느 쪽이든 허용.)

실행: VWORLD_KEY=... .venv/bin/python poc/verify_relief.py
      (DEM은 scratchpad/autosel_dem 캐시 재사용, 없으면 fetch.)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from terrain_engine import project as project_mod
from terrain_engine import source as source_mod
from terrain_engine.relief import classify_relief
from terrain_engine.sources.terrarium import fetch_terrarium

DEMDIR = "scratchpad/autosel_dem"
GRID = 200
REGIONS = [
    ("계림동", "flat", (126.9155, 35.1589, 126.9265, 35.1679)),
    ("세종청사", "flat", (127.2550, 36.4800, 127.2650, 36.4890)),
    ("일산호수", "flat", (126.7650, 37.6550, 126.7750, 37.6640)),
    ("대전둔산", "flat", (127.3800, 36.3500, 127.3900, 36.3590)),
    ("강남역", "flat", (127.0250, 37.4950, 127.0350, 37.5040)),
    ("대구중구", "flat", (128.5900, 35.8650, 128.6000, 35.8740)),
    ("광주상무", "flat", (126.8450, 35.1500, 126.8550, 35.1590)),
    ("수원영통", "flat", (127.0650, 37.2500, 127.0750, 37.2590)),
    ("창원시청", "flat", (128.6800, 35.2200, 128.6900, 35.2290)),
    ("전주서신", "flat", (127.1050, 35.8250, 127.1150, 35.8340)),
    ("여의도", "flat", (126.9200, 37.5200, 126.9300, 37.5290)),
    ("반포한강", "flat", (126.9950, 37.5100, 127.0050, 37.5190)),
    ("인천송도", "flat", (126.6350, 37.3830, 126.6450, 37.3920)),
    ("부산해운대", "flat", (129.1550, 35.1580, 129.1650, 35.1670)),
    ("목포시내", "flat", (126.3900, 34.8050, 126.4000, 34.8140)),
    ("춘천분지", "flat", (127.7250, 37.8780, 127.7350, 37.8870)),
    ("부산서면", "mixed", (129.0550, 35.1530, 129.0650, 35.1620)),
    ("부산초량", "mixed", (129.0330, 35.1130, 129.0440, 35.1225)),
    ("서울부암동", "mixed", (126.9600, 37.5900, 126.9710, 37.5995)),
    ("성남수정", "mixed", (127.1300, 37.4450, 127.1400, 37.4540)),
    ("북한산", "steep", (126.9750, 37.6520, 126.9860, 37.6615)),
    ("지리산", "steep", (127.7300, 35.3300, 127.7400, 35.3390)),
    ("설악산", "steep", (128.4600, 38.1150, 128.4700, 38.1240)),
    ("소백산", "steep", (128.4850, 36.9500, 128.4950, 36.9590)),
]


def main():
    os.makedirs(DEMDIR, exist_ok=True)
    wrong, checks = [], 0
    print(f"{'지역':<12}{'라벨':<7}{'tilt%':>7}{'relief':>8}  {'판정':>7} {'결과'}")
    print("-" * 55)
    for name, lab, b in REGIONS:
        p = f"{DEMDIR}/{b[0]:.3f}_{b[1]:.3f}.tif"
        if not os.path.exists(p):
            fetch_terrarium(b, p)
        LO, LA, Z, _ = source_mod.load_dem(p, b, grid=GRID)
        epsg, _, _ = project_mod.pick_belt((b[0] + b[2]) / 2)
        Xl, Yl, _ = project_mod.project_to_local(LO.ravel(), LA.ravel(), epsg)
        mode, m = classify_relief(Z, Xl, Yl)
        exp = "flat" if lab == "flat" else ("draped" if lab == "steep" else None)
        if exp is None:
            res = "〜(mixed)"
        elif mode == exp:
            res = "✅"; checks += 1
        else:
            res = "❌"; wrong.append(name); checks += 1
        print(f"{name:<12}{lab:<7}{m['tilt_pct']:>7.1f}{m['relief_m']:>8.2f}  {mode:>7} {res}")
    print("-" * 55)
    ok = len(wrong) == 0
    print(f"명확 오분류(flat/steep): {len(wrong)} {wrong}  →  {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
