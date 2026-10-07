"""잡 레지스트리 + 주입 가능한 executor(기본 ProcessPoolExecutor, 참 병렬) + 결과 캐시.

인메모리 레지스트리(단일 프로세스 MVP). 결정적 엔진이라 동일 요청은 결과 zip 재사용.
executor 주입: 기본=ProcessPoolExecutor(프로덕션 참 병렬). 테스트는 ThreadPoolExecutor 주입
(spawn ProcessPool엔 monkeypatch가 안 넘어가므로). 스케일 시 이 모듈 백엔드만 교체.
"""
import json
import os
import shutil
import uuid
from concurrent.futures import ProcessPoolExecutor

from . import cache, pipeline


class JobManager:
    def __init__(self, base_dir, key, max_workers=None, executor=None):
        self.base_dir = base_dir
        self.jobs_dir = os.path.join(base_dir, "jobs")
        self.cache_dir = os.path.join(base_dir, "cache")
        self.results_dir = os.path.join(base_dir, "results")   # 결과키→zip
        for d in (self.jobs_dir, self.cache_dir, self.results_dir):
            os.makedirs(d, exist_ok=True)
        self.key = key
        self.pool = (executor if executor is not None
                     else ProcessPoolExecutor(max_workers=max_workers or os.cpu_count()))
        self.jobs = {}       # job_id -> {status, future, error, result, rkey}

    def _result_cache_path(self, rkey):
        return os.path.join(self.results_dir, f"{rkey}.zip")

    def _counts_cache_path(self, rkey):
        return os.path.join(self.results_dir, f"{rkey}.json")   # zip 사이드카

    def submit(self, bbox, options):
        job_id = uuid.uuid4().hex
        rkey = cache.result_key(bbox, options)
        cached = self._result_cache_path(rkey)
        if os.path.exists(cached):                 # 결과 캐시 히트 → 즉시 done
            self.jobs[job_id] = {"status": "done", "future": None, "error": None,
                                 "result": cached, "rkey": rkey,
                                 "counts": self._read_counts(rkey)}
            return job_id
        work_dir = os.path.join(self.jobs_dir, job_id)
        fut = self.pool.submit(pipeline.run_job, bbox, options, self.key,
                               work_dir, self.cache_dir)
        self.jobs[job_id] = {"status": "running", "future": fut, "error": None,
                             "result": None, "rkey": rkey, "counts": None}
        return job_id

    def _read_counts(self, rkey):
        p = self._counts_cache_path(rkey)
        try:
            with open(p) as f:
                return json.load(f)
        except (OSError, ValueError):
            return None                            # 구 캐시(사이드카 없음) → 가드 생략

    def _refresh(self, job_id):
        j = self.jobs[job_id]
        fut = j["future"]
        if fut is None or not fut.done():
            return
        try:
            zip_path, counts = fut.result()
            cached = self._result_cache_path(j["rkey"])
            tmp = cached + ".tmp"                   # 원자적 커밋: cached 존재 ⇒ 완전
            shutil.copyfile(zip_path, tmp)
            os.replace(tmp, cached)
            cpath = self._counts_cache_path(j["rkey"])   # counts 사이드카도 원자적으로
            ctmp = cpath + ".tmp"
            with open(ctmp, "w") as f:
                json.dump(counts, f)
            os.replace(ctmp, cpath)
            j.update(status="done", result=cached, counts=counts, future=None)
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
        return j["result"] if j else None

    def shutdown(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
