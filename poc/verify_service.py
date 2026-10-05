"""라이브 verify: 실 VWorld/terrarium으로 서비스 end-to-end + 2차 캐시 히트 가속.

API(POST /jobs → polling → /result zip)를 TestClient로 구동. 기본 ProcessPoolExecutor
(참 병렬, 실 네트워크라 monkeypatch 불필요). 2차 동일 요청은 결과 캐시로 즉시 done.
실행: VWORLD_KEY=... PYTHONPATH=. .venv/bin/python poc/verify_service.py
"""
import os
import sys
import time
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient

from service.app import create_app

BBOX = [126.9155, 35.1589, 126.9265, 35.1679]   # 계림동


def run_once(client, label):
    t0 = time.time()
    r = client.post("/jobs", json={"bbox": BBOX,
                                   "options": {"formats": ["obj", "3ds"], "flat_slabs": True}})
    jid = r.json()["job_id"]
    while client.get(f"/jobs/{jid}").json()["status"] not in ("done", "failed"):
        time.sleep(0.5)
    st = client.get(f"/jobs/{jid}").json()
    dt = time.time() - t0
    print(f"  [{label}] status={st['status']} {dt:.1f}s err={st.get('error')}")
    return jid, st, dt


def main():
    if not os.environ.get("VWORLD_KEY"):
        print("VWORLD_KEY 필요"); return 2
    os.makedirs("poc/out_service", exist_ok=True)
    app = create_app(base_dir="poc/out_service", max_workers=2)
    with TestClient(app) as client:
        jid1, st1, dt1 = run_once(client, "1차(fetch+convert)")
        zbytes = b""
        if st1["status"] == "done":
            r = client.get(f"/jobs/{jid1}/result")
            zbytes = r.content
            open("poc/out_service/terrain.zip", "wb").write(zbytes)
        names = (zipfile.ZipFile("poc/out_service/terrain.zip").namelist()
                 if zbytes[:2] == b"PK" else [])
        _jid2, st2, dt2 = run_once(client, "2차(결과 캐시)")

    checks = [
        ("1차 done", st1["status"] == "done"),
        ("result zip 다운로드·PK매직", zbytes[:2] == b"PK"),
        ("zip에 terrain.obj·terrain.3ds",
         any("obj" in n for n in names) and any("3ds" in n for n in names)),
        ("2차 done", st2["status"] == "done"),
        ("2차 캐시 히트 가속(2차 < 1차×0.5)", dt1 > 0 and dt2 < dt1 * 0.5),
    ]
    print("=" * 60)
    print(f"3ds·zip 파일: {names}")
    for n, ok in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {n}")
    passed = all(c[1] for c in checks)
    print("전체 통과 ✅" if passed else "실패 ❌")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
