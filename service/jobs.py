"""잡 레지스트리 + 주입 가능한 executor(기본 ProcessPoolExecutor, 참 병렬) + 결과 캐시.

인메모리 레지스트리(단일 프로세스 MVP). 결정적 엔진이라 동일 요청은 결과 zip 재사용.
executor 주입: 기본=ProcessPoolExecutor(프로덕션 참 병렬). 테스트는 ThreadPoolExecutor 주입
(spawn ProcessPool엔 monkeypatch가 안 넘어가므로). 스케일 시 이 모듈 백엔드만 교체.
"""
import json
import os
import uuid
from concurrent.futures import ProcessPoolExecutor

from . import cache, pipeline


class JobManager:
    def __init__(self, base_dir, key, store, max_workers=None, executor=None):
        self.base_dir = base_dir
        self.jobs_dir = os.path.join(base_dir, "jobs")   # 잡별 로컬 작업/스테이징
        os.makedirs(self.jobs_dir, exist_ok=True)
        self.store = store                               # 소스·결과 캐시 소유
        self.key = key
        self.pool = (executor if executor is not None
                     else ProcessPoolExecutor(max_workers=max_workers or os.cpu_count()))
        self.jobs = {}       # job_id -> {status, future, error, result, rkey}

    def _result_key(self, rkey):
        return f"results/{rkey}.zip"

    def _counts_key(self, rkey):
        return f"results/{rkey}.json"                    # zip 사이드카

    def submit(self, bbox, options):
        job_id = uuid.uuid4().hex
        rkey = cache.result_key(bbox, options)
        if self.store.exists(self._result_key(rkey)):     # 결과 캐시 히트 → 즉시 done
            self.jobs[job_id] = {"status": "done", "future": None, "error": None,
                                 "result": None, "rkey": rkey,
                                 "counts": self._read_counts(rkey)}
            return job_id
        work_dir = os.path.join(self.jobs_dir, job_id)
        fut = self.pool.submit(pipeline.run_job, bbox, options, self.key,
                               work_dir, self.store)
        self.jobs[job_id] = {"status": "running", "future": fut, "error": None,
                             "result": None, "rkey": rkey, "counts": None}
        return job_id

    def _read_counts(self, rkey):
        try:
            return json.loads(self.store.get_bytes(self._counts_key(rkey)))
        except Exception:
            return None                            # 구 캐시(사이드카 없음) → 가드 생략

    def _refresh(self, job_id):
        j = self.jobs[job_id]
        fut = j["future"]
        if fut is None or not fut.done():
            return
        try:
            zip_path, counts = fut.result()
            with open(zip_path, "rb") as f:
                self.store.put_bytes(self._result_key(j["rkey"]), f.read())
            self.store.put_bytes(self._counts_key(j["rkey"]), json.dumps(counts).encode())
            j.update(status="done", counts=counts, future=None)
        except Exception as e:                     # fail-fast: 예외 → failed
            j.update(status="failed", error=f"{type(e).__name__}: {e}", future=None)

    def status(self, job_id):
        if job_id not in self.jobs:
            return None
        self._refresh(job_id)
        j = self.jobs[job_id]
        return {"job_id": job_id, "status": j["status"], "error": j["error"],
                "counts": j.get("counts")}

    def result_path(self, job_id):
        self._refresh(job_id)
        j = self.jobs.get(job_id)
        if not j or j["status"] != "done":
            return None
        local = os.path.join(self.jobs_dir, f"{job_id}_result.zip")
        self.store.get_to_file(self._result_key(j["rkey"]), local)
        return local

    def shutdown(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
