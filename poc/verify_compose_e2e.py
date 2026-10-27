"""S4 Plan C 컨테이너 E2E verify: 실 docker compose 스택(web:3000 → converter:8000) →
실 계림동 변환(전 9포맷) → zip 내용 검증.

컨테이너 안에서 증명하려는 것:
  - GIS 스택(rasterio/shapely/pyproj) wheel 동작 (obj/3ds/dxf)
  - Blender + python3-numpy 동작 (fbx — 없으면 "No module named numpy"로 전체 실패)
  - openskp 동작 (skp)
  - material.mtl 포함 (서비스 zip mtl 버그 가드, f6bd664)
  - FilesystemBlobStore(named volume) 경로

실행: python verify_compose_e2e.py   (web 컨테이너가 :3000에 떠 있어야 함)
"""
import io
import json
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile

BASE = os.environ.get("BASE", "http://localhost:3000")
BBOX = [126.9155, 35.1589, 126.9265, 35.1679]  # 계림동 (demo-region-preference)
FORMATS = ["obj", "stl", "mesh_dxf", "contour_dxf", "siteplan_dxf",
           "colorplan_dxf", "skp", "fbx", "3ds"]
DEADLINE_S = int(os.environ.get("DEADLINE_S", "300"))

checks = []


def check(name, ok, detail=""):
    checks.append(ok)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")


def _get(url, timeout=90):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def _post_json(url, payload, timeout=90):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data,
                                 headers={"content-type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def main():
    print(f"대상: {BASE}  (전 9포맷, deadline {DEADLINE_S}s)")

    # 1. 랜딩
    s, b, _ = _get(f"{BASE}/", timeout=30)
    check("랜딩 200", s == 200, f"status={s} {len(b)}B")

    # 2. POST /api/jobs (same-origin 프록시 → converter)
    s, b = _post_json(f"{BASE}/api/jobs",
                      {"bbox": BBOX, "options": {"formats": FORMATS, "flat_slabs": True}})
    check("프록시 POST 2xx", s in (200, 202), f"status={s} body={b[:200]!r}")
    jid = json.loads(b or b"{}").get("job_id")
    check("job_id 발급", bool(jid), f"job_id={jid}")
    if not jid:
        return 1

    # 3. 폴링
    t0 = time.time()
    st = {}
    while time.time() - t0 < DEADLINE_S:
        _, sb, _ = _get(f"{BASE}/api/jobs/{jid}", timeout=30)
        st = json.loads(sb or b"{}")
        if st.get("status") in ("done", "failed"):
            break
        time.sleep(1.5)
    dt = time.time() - t0
    check("변환 done", st.get("status") == "done",
          f"status={st.get('status')} {dt:.1f}s err={st.get('error')}")
    print(f"      counts: buildings={st.get('n_buildings')} pavement={st.get('n_pavement_polys')} "
          f"parcels={st.get('n_parcels')} mode={st.get('terrain_mode')}")
    if st.get("status") != "done":
        return 1

    # 4. 결과 zip
    rs, rb, rh = _get(f"{BASE}/api/jobs/{jid}/result", timeout=120)
    check("결과 200", rs == 200, f"status={rs}")
    check("zip 시그니처(PK)", rb[:2] == b"PK", f"{len(rb)} bytes")
    try:
        names = zipfile.ZipFile(io.BytesIO(rb)).namelist()
    except zipfile.BadZipFile:
        names = []
    lower = [n.lower() for n in names]
    check(".obj 포함", any(n.endswith(".obj") for n in lower), str(names))
    check("material.mtl 포함(mtl버그 가드)", any(n.endswith(".mtl") for n in lower), "")
    check(".fbx 포함(Blender+numpy)", any(n.endswith(".fbx") for n in lower), "")
    check(".skp 포함(openskp)", any(n.endswith(".skp") for n in lower), "")
    check(".3ds 포함", any(n.endswith(".3ds") for n in lower), "")
    check(".dxf 포함", any(n.endswith(".dxf") for n in lower), "")
    check(".stl 포함", any(n.endswith(".stl") for n in lower), "")
    print(f"      zip entries ({len(names)}): {names}")

    passed = sum(checks)
    print(f"\n{'='*48}\n결과: {passed}/{len(checks)} PASS  ({dt:.1f}s 변환)\n{'='*48}")
    return 0 if passed == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
