"""자동 지형선택(auto_terrain) 서비스 end-to-end 라이브 verify.

실 service.pipeline.run_job(진짜 VWorld + terrarium fetch → convert → counts)으로
다양한 지형을 돌려 terrain_mode가 올바른지 게이트. 엔진 단독이 아니라 서비스 배선까지 확인.

게이트: 명확 라벨(flat/draped) 전부 일치. (relief 모듈 단위·22지역 회귀는 poc/verify_relief.py.)
실행: VWORLD_KEY=... .venv/bin/python poc/verify_auto_terrain.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from service import pipeline
from service.blobstore import FilesystemBlobStore

# (이름, bbox, 기대 모드) — 도심/강변/해안=flat, 구릉/산지=draped
REGIONS = [
    ("계림동(도심)", (126.9155, 35.1589, 126.9265, 35.1679), "flat"),
    ("여의도(강변도심)", (126.9200, 37.5200, 126.9300, 37.5290), "flat"),
    ("부산해운대(해안)", (129.1550, 35.1580, 129.1650, 35.1670), "flat"),
    ("서울부암동(구릉)", (126.9600, 37.5900, 126.9710, 37.5995), "draped"),
    ("북한산(산지)", (126.9750, 37.6520, 126.9860, 37.6615), "draped"),
    ("지리산(산지)", (127.7300, 35.3300, 127.7400, 35.3390), "draped"),
]


def main():
    key = os.environ.get("VWORLD_KEY")
    if not key:
        print("VWORLD_KEY 필요"); return 2
    work = "scratchpad/autoterrain_verify"
    cache = "scratchpad/svc_cache"
    os.makedirs(work, exist_ok=True)
    os.makedirs(cache, exist_ok=True)
    store = FilesystemBlobStore(cache)
    print("run_job(auto_terrain=True) 라이브 — 실 VWorld+terrarium:")
    print(f"{'지역':<18}{'건물':>6}{'tilt%':>7}{'relief':>8}  {'모드':>7} {'기대':>7} {'결과'}")
    print("-" * 62)
    ok = 0
    for name, bbox, exp in REGIONS:
        wd = os.path.join(work, name.split("(")[0])
        try:
            _zip, c = pipeline.run_job(
                list(bbox), {"formats": ["obj"], "grid": 200, "auto_terrain": True},
                key, wd, store)
        except Exception as e:
            print(f"{name:<18}  ERROR {type(e).__name__}: {e}")
            continue
        mode = c["terrain_mode"]
        res = "✅" if mode == exp else "❌"
        if mode == exp:
            ok += 1
        print(f"{name:<18}{c['n_buildings']:>6}{c['terrain_tilt_pct']:>7.1f}"
              f"{c['terrain_relief_m']:>8.1f}  {mode:>7} {exp:>7} {res}")
    print("-" * 62)
    passed = ok == len(REGIONS)
    print(f"{ok}/{len(REGIONS)} 일치 → {'PASS' if passed else 'FAIL'}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
