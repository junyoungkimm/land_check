"""라이브 verify (S2 웹 프론트): 실제 Next 프록시 → 실제 S1 백엔드 → 실제 zip.

유닛(58)·모킹 e2e(2)가 커버하지 못하는 유일한 심(seam) = 브라우저 same-origin
`/api/jobs/*` 프록시가 국내 S1으로 실제 중계하고 결과 zip을 스트리밍하는 경로.
이 스크립트는 그 경로를 실데이터(계림동)로 end-to-end 구동한다:

  S1(uvicorn :8000) + Next(next dev :3100, S1_BASE_URL=:8000) 기동 →
  POST /api/jobs → 폴링 → GET /result(zip) → zip 내용(.obj) 검증.

실행: VWORLD_KEY=... PYTHONPATH=. .venv/bin/python poc/verify_web_s2.py
"""
import io
import json
import os
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "web")
S1_PORT = 8000
WEB_PORT = 3100
BBOX = [126.9155, 35.1589, 126.9265, 35.1679]  # 계림동
DEADLINE_S = 220  # 전체 상한(네트워크 fetch+변환 포함)


def _get(url, timeout=60):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.status, r.read(), dict(r.headers)


def _post_json(url, payload, timeout=60):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url, data=data, headers={"content-type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _wait_port_http(url, label, timeout_s):
    """url이 HTTP로 응답(비-연결오류)할 때까지 폴링."""
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        try:
            urllib.request.urlopen(url, timeout=5)
            print(f"  · {label} up ({time.time() - t0:.1f}s)")
            return True
        except urllib.error.HTTPError:
            # HTTP 응답(4xx/5xx)이 왔다 = 서버는 떠 있음
            print(f"  · {label} up ({time.time() - t0:.1f}s, http err ok)")
            return True
        except (urllib.error.URLError, ConnectionError, OSError):
            time.sleep(0.5)
    return False


def main():
    if not os.environ.get("VWORLD_KEY"):
        print("VWORLD_KEY 필요"); return 2

    env_s1 = {**os.environ, "SERVICE_DIR": os.path.join(ROOT, "poc", "out_web_s2")}
    env_web = {**os.environ, "S1_BASE_URL": f"http://localhost:{S1_PORT}"}

    procs = []
    checks = []

    def check(name, ok, detail=""):
        checks.append((name, ok, detail))
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}{(' — ' + detail) if detail else ''}")

    try:
        print("S1 백엔드 기동 (uvicorn :%d)…" % S1_PORT)
        p_s1 = subprocess.Popen(
            [os.path.join(ROOT, ".venv", "bin", "uvicorn"),
             "service.app:create_app", "--factory", "--port", str(S1_PORT)],
            cwd=ROOT, env=env_s1, start_new_session=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        procs.append(p_s1)

        print("Next 프론트 기동 (next dev :%d, S1_BASE_URL→:%d)…" % (WEB_PORT, S1_PORT))
        p_web = subprocess.Popen(
            ["npm", "run", "dev", "--", "--port", str(WEB_PORT)],
            cwd=WEB, env=env_web, start_new_session=True,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        procs.append(p_web)

        s1_ok = _wait_port_http(f"http://localhost:{S1_PORT}/docs", "S1", 60)
        web_ok = _wait_port_http(f"http://localhost:{WEB_PORT}/convert", "Next", 90)
        check("두 서버 기동", s1_ok and web_ok)
        if not (s1_ok and web_ok):
            return 1

        base = f"http://localhost:{WEB_PORT}"
        print("POST /api/jobs (same-origin 프록시 → S1)…")
        status, body = _post_json(
            f"{base}/api/jobs",
            {"bbox": BBOX, "options": {"formats": ["obj"], "flat_slabs": True}},
            timeout=90,
        )
        check("프록시 POST 2xx", status in (200, 202), f"status={status}")
        job = json.loads(body or b"{}")
        jid = job.get("job_id")
        check("job_id 발급", bool(jid), f"job_id={jid}")
        if not jid:
            return 1

        print("폴링 /api/jobs/%s…" % jid)
        t0 = time.time()
        st = {}
        while time.time() - t0 < DEADLINE_S:
            _, sb, _ = _get(f"{base}/api/jobs/{jid}", timeout=30)
            st = json.loads(sb or b"{}")
            if st.get("status") in ("done", "failed"):
                break
            time.sleep(1.0)
        dt = time.time() - t0
        check("변환 done", st.get("status") == "done", f"status={st.get('status')} {dt:.1f}s err={st.get('error')}")
        if st.get("status") != "done":
            return 1

        print("GET /api/jobs/%s/result (zip 스트리밍)…" % jid)
        rstatus, rbytes, rheaders = _get(f"{base}/api/jobs/{jid}/result", timeout=90)
        check("결과 200", rstatus == 200, f"status={rstatus}")
        cd = rheaders.get("content-disposition", "") or rheaders.get("Content-Disposition", "")
        check("Content-Disposition attachment", "attachment" in cd and "terrain.zip" in cd, cd)
        check("zip 시그니처(PK)", rbytes[:2] == b"PK", f"{len(rbytes)} bytes")
        try:
            zf = zipfile.ZipFile(io.BytesIO(rbytes))
            names = zf.namelist()
        except zipfile.BadZipFile:
            names = []
        has_obj = any(n.lower().endswith(".obj") for n in names)
        check(".obj 산출물 포함", has_obj, f"entries={names}")

        passed = sum(1 for _, ok, _ in checks if ok)
        print(f"\n{'='*48}\n결과: {passed}/{len(checks)} PASS\n{'='*48}")
        return 0 if passed == len(checks) else 1

    finally:
        for p in procs:
            try:
                os.killpg(os.getpgid(p.pid), signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(os.getpgid(p.pid), signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    pass


if __name__ == "__main__":
    sys.exit(main())
