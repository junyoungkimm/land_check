"""FastAPI 라우트(얇게). 검증→잡 제출→상태→결과 zip. 잡 로직은 JobManager.

create_app는 executor 주입 가능(기본 ProcessPoolExecutor). 테스트는 ThreadPoolExecutor 주입.
"""
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from .jobs import JobManager
from .models import JobRequest


def create_app(base_dir=None, key=None, max_workers=None, executor=None):
    base_dir = base_dir or os.environ.get("SERVICE_DIR", "/tmp/land_check_service")
    key = key if key is not None else os.environ.get("VWORLD_KEY", "")
    app = FastAPI(title="land_check conversion API")
    mgr = JobManager(base_dir=base_dir, key=key, max_workers=max_workers, executor=executor)
    app.state.mgr = mgr

    @app.post("/jobs", status_code=202)
    def create_job(body: dict):
        try:
            req = JobRequest(**body)                 # 검증 실패 → 400
        except (ValidationError, ValueError, TypeError) as e:
            raise HTTPException(status_code=400, detail=str(e))
        jid = mgr.submit(req.bbox, req.options)
        return {"job_id": jid, "status": mgr.status(jid)["status"]}

    @app.get("/jobs/{job_id}")
    def job_status(job_id: str):
        st = mgr.status(job_id)
        if st is None:
            raise HTTPException(status_code=404, detail="job not found")
        return st

    @app.get("/jobs/{job_id}/result")
    def job_result(job_id: str):
        st = mgr.status(job_id)
        if st is None:
            raise HTTPException(status_code=404, detail="job not found")
        if st["status"] != "done":
            return JSONResponse(status_code=409, content={"detail": st["status"]})
        return FileResponse(mgr.result_path(job_id), media_type="application/zip",
                            filename="terrain.zip")

    @app.on_event("shutdown")
    def _stop():
        mgr.shutdown()

    return app
