"""지도검색 라이브 verify: 실 Next /api/geocode → 실 VWorld.

사전: web/.env.local 에 VWORLD_KEY 설정 후
  (cd web && npm run dev)  # :3000
그다음:  VWORLD_KEY=... .venv/bin/python poc/verify_map_search.py

BASE 환경변수로 포트 변경 가능(기본 http://localhost:3000).
"""
import json
import os
import sys
import urllib.parse
import urllib.request

BASE = os.environ.get("BASE", "http://localhost:3000")
CHECKS = []


def check(name, ok, detail=""):
    CHECKS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")


def geocode(q):
    url = f"{BASE}/api/geocode?q=" + urllib.parse.quote(q)
    with urllib.request.urlopen(url, timeout=15) as r:
        return r.status, json.load(r)


def main():
    # 1) 구/동 검색
    st, body = geocode("강남구")
    results = body.get("results", [])
    check("강남구 200 OK", st == 200, f"(status={st})")
    check("강남구 결과 1+개", len(results) >= 1, f"(n={len(results)})")
    if results:
        r0 = results[0]
        check(
            "좌표 한반도 범위",
            124 < r0["lon"] < 132 and 33 < r0["lat"] < 39,
            f"({r0['lat']},{r0['lon']})",
        )
        check("kind 필드 존재", r0.get("kind") in ("district", "address"))

    # 2) 데모 지역
    st2, body2 = geocode("계림동")
    check(
        "계림동 결과 1+개",
        len(body2.get("results", [])) >= 1,
        f"(n={len(body2.get('results', []))})",
    )

    # 3) 무결과도 200·빈 배열
    st3, body3 = geocode("ㅁㄴㅇㄹㅁㄴㅇㄹ없는동네")
    check("무결과 200·results=[]", st3 == 200 and body3.get("results") == [], f"(status={st3})")

    failed = [c for c in CHECKS if not c[1]]
    print(f"\n{'=' * 40}\n{len(CHECKS) - len(failed)}/{len(CHECKS)} PASS")
    print("\n[수동 눈 게이트] 브라우저 http://localhost:3000/convert 에서:")
    print("  - '강남구' 검색 → 드롭다운 → 선택 → 지도가 강남으로 이동(flyTo)")
    print("  - 선택 지점에 핀 표시 + 기본 사각형 제안 + 사이드바 면적(㎢) 표시")
    print("  - '영역 지우기' → 사각형·핀·면적 사라짐")
    print("  - 우상단 줌(+/-)·현재위치 컨트롤 동작")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
