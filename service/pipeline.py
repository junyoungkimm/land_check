"""워커: 소스 fetch(캐시) → convert() 그대로 호출 → 출력 zip. 프로세스 풀에서 실행.

엔진 로직 재구현 없음(정확성=단일 진실 소스). 예외는 호출자(jobs)가 잡아 failed 매핑.
"""
import os
import zipfile

from . import sources
from terrain_engine import Options, convert


def run_job(bbox, options, key, work_dir, cache_dir):
    """fetch→convert→zip. -> (zip 경로, counts). 실패 시 예외 그대로 raise(fail-fast).

    counts = {n_buildings, n_pavement_polys, n_parcels} — 빈 영역 가드 근거(ProcessPool
    경계를 넘어야 하니 Report 대신 picklable dict로 반환). 캐시 재사용 위해 jobs가 영속화.
    """
    os.makedirs(work_dir, exist_ok=True)
    layers = sources.fetch_all(bbox, key, cache_dir)
    opt = Options(
        out_dir=work_dir,
        grid=int(options.get("grid", 200)),
        formats=tuple(options["formats"]),
        flat_slabs=bool(options.get("flat_slabs", False)),
        flatten=bool(options.get("flatten", False)),
        texture=bool(options.get("texture", False)),
        auto_terrain=bool(options.get("auto_terrain", False)),
    )
    report = convert(
        layers["dem_path"], tuple(bbox), opt,
        buildings=layers.get("buildings"), cadastre=layers.get("cadastre"),
        landcover=layers.get("landcover"), roads=layers.get("roads"))
    zip_path = os.path.join(work_dir, "result.zip")
    # work_dir 산출물 전체를 담는다 — report.files엔 없는 obj 재질(material.mtl)·텍스처(png)
    # 사이드카까지 포함해야 다운로드 obj 색이 유지된다(사이드카 누락 시 회색 obj). work_dir는
    # 잡마다 고유(uuid)라 스테일 없음. members를 먼저 모아 아래서 생길 result.zip은 제외.
    members = sorted(n for n in os.listdir(work_dir)
                     if os.path.isfile(os.path.join(work_dir, n)))
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in members:
            z.write(os.path.join(work_dir, name), arcname=name)
    counts = {"n_buildings": report.n_buildings,
              "n_pavement_polys": report.n_pavement_polys,
              "n_parcels": report.n_parcels,
              "terrain_mode": report.terrain_mode,          # auto_terrain 결과(웹 노출/override 근거)
              "terrain_tilt_pct": report.terrain_tilt_pct,
              "terrain_relief_m": report.terrain_relief_m}
    return zip_path, counts
