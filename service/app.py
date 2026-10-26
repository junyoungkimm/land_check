"""FastAPI 라우트(얇게). 검증→잡 제출→상태→결과 zip. 잡 로직은 JobManager.

create_app는 executor 주입 가능(기본 ProcessPoolExecutor). 테스트는 ThreadPoolExecutor 주입.
"""
import os

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from .blobstore import make_blobstore
from .jobs import JobManager
from .models import JobRequest, JobStatus, is_empty_result


def create_app(base_dir=None, key=None, max_workers=None, executor=None, store=None):
    base_dir = base_dir or os.environ.get("SERVICE_DIR", "/tmp/land_check_service")
    key = key if key is not None else os.environ.get("VWORLD_KEY", "")
    store = store if store is not None else make_blobstore(os.path.join(base_dir, "cache"))
    app = FastAPI(title="land_check conversion API")
    mgr = JobManager(base_dir=base_dir, key=key, store=store,
                     max_workers=max_workers, executor=executor)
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
    def job_status(job_id: str) -> JobStatus:
        st = mgr.status(job_id)
        if st is None:
            raise HTTPException(status_code=404, detail="job not found")
        counts = st.get("counts")
        out = JobStatus(job_id=st["job_id"], status=st["status"], error=st["error"])
        if st["status"] == "done" and counts is not None:   # 빈 영역 가드 + 지형모드 근거
            out.empty = is_empty_result(counts)
            out.n_buildings = counts.get("n_buildings")
            out.n_pavement_polys = counts.get("n_pavement_polys")
            out.n_parcels = counts.get("n_parcels")
            out.terrain_mode = counts.get("terrain_mode")
            out.terrain_tilt_pct = counts.get("terrain_tilt_pct")
            out.terrain_relief_m = counts.get("terrain_relief_m")
        return out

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
