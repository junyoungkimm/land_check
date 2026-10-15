"""convert() 오케스트레이터 — 스펙 §1 공개 API.

지형(source→project→mesh→contour→export→validate) + 선택적 건물·지적·피복 레이어.
"""
import os

import numpy as np
import trimesh

from . import building as building_mod
from . import cadastre as cadastre_mod
from . import contour as contour_mod
from . import drape as drape_mod
from . import export as export_mod
from . import landcover as landcover_mod
from . import marking as marking_mod
from . import mesh as mesh_mod
from . import pavement as pavement_mod
from . import project as project_mod
from . import relief as relief_mod
from . import slab as slab_mod
from . import source as source_mod
from . import validate as validate_mod
from .types import Report


def convert(dem_source, bbox, options, buildings=None, cadastre=None, landcover=None, roads=None):
    """GeoTIFF + BBox(EPSG:4326) + (선택)건물·지적·피복 → 3D/CAD 파일 + Report.

    buildings/cadastre/landcover 미지정 시 지형 전용(하위호환).
    landcover 지정 시 obj·mesh_dxf가 채색 모드(클래스별 재질·레이어)로 출력된다.

    Raises:
        BBoxOutsideDemError: BBox가 DEM 범위 밖이거나 유효 데이터가 없을 때 (스펙 §5)
    """
    if options.texture and not landcover:
        raise ValueError("texture=True는 landcover 필요")  # fail-fast(무거운 DEM 처리 전)
    os.makedirs(options.out_dir, exist_ok=True)
    report = Report()

    # 1. DEM 읽기 + 클리핑
    LO, LA, Z, warns = source_mod.load_dem(dem_source, bbox, grid=options.grid)
    report.warnings.extend(warns)
    grid = Z.shape[0]

    # 2. belt + 미터 변환 (origin 확보 → 건물/지적 공유; Xl/Yl은 자동 지형판단에도 사용)
    lon_center = (bbox[0] + bbox[2]) / 2.0
    epsg, _cm, warns = project_mod.pick_belt(lon_center)
    report.warnings.extend(warns)
    report.epsg = epsg
    Xl, Yl, origin = project_mod.project_to_local(LO.ravel(), LA.ravel(), epsg)

    # 2b. 지형 모드 — auto_terrain면 원본 Z의 기복으로 flat(도심)/draped(산) 자동 선택(relief 모듈).
    # 평탄화 前(원본 Z)에 판단해야 정확. 명시 flat_slabs도 그대로 존중(auto off 시).
    use_flat = options.flat_slabs
    if options.auto_terrain:
        _mode, _rm = relief_mod.classify_relief(Z, Xl, Yl)
        use_flat = (_mode == "flat")
        report.terrain_tilt_pct = _rm["tilt_pct"]
        report.terrain_relief_m = _rm["relief_m"]
    report.terrain_mode = "flat" if use_flat else "draped"

    # 2c. 평탄화(옵션) — use_flat면 대지 z=0(슬래브 절대0 기준 정합), flatten이면 최저고도 상수.
    # Z가 메쉬·elev_fn·등고선의 단일 소스라 여기 한 곳만 눌러도 전부 반응(등고선 zmin==zmax 자동0 등).
    # xy는 불변(실무자 'xy 정확·height off'). (스펙 확장)
    if use_flat:
        Z = np.zeros_like(Z)           # 슬래브(절대 0 기준·SLAB_BASE)와 정합 — 바닥·건물도 0
    elif options.flatten:
        Z = np.full_like(Z, float(Z.min()))

    # 3. 지형 메쉬 — use_flat면 삼각망 대신 평평 바닥 quad(클래스 슬래브가 피복을 담당)
    if use_flat:
        zc = float(Z.min())
        x0, y0, x1, y1 = float(Xl.min()), float(Yl.min()), float(Xl.max()), float(Yl.max())
        mesh = trimesh.Trimesh(
            vertices=[[x0, y0, zc], [x1, y0, zc], [x1, y1, zc], [x0, y1, zc]],
            faces=[[0, 1, 2], [0, 2, 3]], process=False)
    else:
        mesh = mesh_mod.build_mesh(Xl, Yl, Z.ravel())
    report.n_points = len(mesh.vertices)
    report.n_triangles = len(mesh.faces)

    # 4. 피복·건물·지적 레이어 (선택)
    face_classes = None
    pavements = []
    landcover_polys = {}       # 녹지·하천 클린 2D 폴리곤(siteplan용, 삼각분류 지그재그 대신 원본 경계)
    elev_fn = drape_mod.make_elevation_fn(bbox, Z)
    if landcover:
        # dict 아닌 항목은 스킵+경고(격리 철학 — 나쁜 항목 1개가 convert 중단 못 함, A4)
        bad = sum(1 for it in landcover if not isinstance(it, dict))
        if bad:
            report.warnings.append(f"피복 항목 {bad}개가 dict 아님 — 무시")
        items = [it for it in landcover if isinstance(it, dict)]
        clipbox = (float(Xl.min()), float(Yl.min()),   # DEM(bbox) 미터 범위 — 지형 밖 배제(리뷰 #8)
                   float(Xl.max()), float(Yl.max()))
        if use_flat:
            # 클린 폴리곤 평평 압출 슬래브 — 드레이프/삼각분류 대신 slab.build_slabs 한 경로로.
            class_rings = {}
            for it in items:
                cls = it.get("class")
                for ring in it.get("rings") or []:
                    class_rings.setdefault(cls, []).append(ring)
            pavements = slab_mod.build_slabs(
                class_rings, epsg, origin, clipbox, options.smooth_deg)
            face_classes = None
            report.n_pavement_polys = len(pavements)
        else:
            # 라우팅은 여기 한 곳에서 결정(리뷰 #6): DRAPED(road·parking)는 드레이프 면,
            # 나머지는 삼각형 분류(스펙 §2·§4). drape_pavement엔 draped만 넘긴다.
            draped = [it for it in items
                      if it.get("class") in landcover_mod.DRAPED_CLASSES]
            classify_items = [it for it in items
                              if it.get("class") not in landcover_mod.DRAPED_CLASSES]
            face_classes, n_polys, lwarns = landcover_mod.classify_faces(
                classify_items, mesh, epsg, origin)
            report.warnings.extend(lwarns)
            report.n_landcover_polys = n_polys
            report.landcover_coverage = float(
                100.0 * (face_classes != "ground").sum() / len(face_classes))
            pavements, pwarns = pavement_mod.drape_pavement(
                draped, epsg, origin, elev_fn, options.densify_m, clipbox=clipbox,
                smooth_deg=options.smooth_deg)
            report.warnings.extend(pwarns)
            report.n_pavement_polys = len(pavements)
            # 녹지·하천·산림: 삼각분류(지그재그)와 별개로 원본 링을 미터 클린 폴리곤화(siteplan용).
            # 실무자 '선에 맞게 잘라서' — bbox 클립 후 벡터 경계 그대로.
            from shapely.geometry import box as _box
            clip_rect = _box(*clipbox)
            for it in classify_items:
                cls = it.get("class")
                if cls not in ("green", "water", "forest"):
                    continue
                for ring in it.get("rings", []):
                    poly, _reason = landcover_mod.prepare_ring_polygon(ring, epsg, origin)
                    if poly is None:
                        continue
                    poly = poly.intersection(clip_rect)
                    if poly.is_empty:
                        continue
                    for pg in (poly.geoms if poly.geom_type == "MultiPolygon" else [poly]):
                        if pg.geom_type == "Polygon" and not pg.is_empty:
                            ext = list(pg.exterior.coords)
                            if options.smooth_deg > 0:      # 녹지·하천도 선형 스무딩(코너 보존)
                                from .smooth import smooth_polyline
                                ext = smooth_polyline(ext, angle_threshold_deg=options.smooth_deg,
                                                      iterations=2, closed=True)
                            landcover_polys.setdefault(cls, []).append(ext)
    if roads:
        mclip = (float(Xl.min()), float(Yl.min()), float(Xl.max()), float(Yl.max()))
        markings, mwarns = marking_mod.generate_markings(
            roads, epsg, origin, elev_fn, options.densify_m, clipbox=mclip)
        report.warnings.extend(mwarns)
        report.n_marking_polys = len(markings)
        centerlines, cwarns = marking_mod.generate_centerlines(
            roads, epsg, origin, elev_fn, options.densify_m, clipbox=mclip)
        report.warnings.extend(cwarns)
        report.n_road_centerlines = len(centerlines)
        pavements = pavements + markings + centerlines   # 드레이프 export 경로 합류
    bld_results = []
    if buildings:
        bclip = (float(Xl.min()), float(Yl.min()),     # 지형 밖 돌출 제거 — 건물도 bbox 클립(③)
                 float(Xl.max()), float(Yl.max()))
        bld_results, bwarns = building_mod.extrude_buildings(
            buildings, epsg, origin, elev_fn,
            options.floor_height, options.default_levels, clipbox=bclip)
        report.warnings.extend(bwarns)
        report.n_buildings = len(bld_results)
        report.n_buildings_assumed = sum(1 for b in bld_results if b["assumed"])
    parcels = []
    if cadastre:
        parcels, cwarns = cadastre_mod.project_parcels(
            cadastre, epsg, origin, elev_fn, options.densify_m)
        report.warnings.extend(cwarns)
        report.n_parcels = len(parcels)

    # 5. 출력
    files = export_mod.export_mesh_files(
        mesh, options.out_dir, options.formats,
        buildings=bld_results, cadastre=parcels, face_classes=face_classes,
        texture=options.texture, pavements=pavements, warnings=report.warnings)
    contours = []
    if "contour_dxf" in options.formats or "siteplan_dxf" in options.formats:
        contours = contour_mod.extract_contours(
            Xl.reshape(grid, grid), Yl.reshape(grid, grid), Z,
            interval=options.contour_interval, major_every=options.major_every)
        report.n_contours = len(contours)
    if "contour_dxf" in options.formats:
        files["contour_dxf"] = export_mod.export_contour_dxf(contours, options.out_dir)
    if "siteplan_dxf" in options.formats:
        road_cls = (marking_mod.project_centerlines(
            roads, epsg, origin,
            clipbox=(float(Xl.min()), float(Yl.min()), float(Xl.max()), float(Yl.max())))
            if roads else [])
        files["siteplan_dxf"] = export_mod.export_siteplan_dxf(
            bld_results, parcels, contours, options.out_dir,
            pavements=pavements, landcover_polys=landcover_polys,
            road_centerlines=road_cls)
    if "colorplan_dxf" in options.formats:         # 2D 채색 평면(클린 색면, 삼각형 없음)
        extent = (float(Xl.min()), float(Yl.min()), float(Xl.max()), float(Yl.max()))
        files["colorplan_dxf"] = export_mod.export_colorplan_dxf(
            bld_results, pavements, landcover_polys, options.out_dir, extent=extent)
    report.files = files

    # 6. 검증
    report.scale_error_pct = validate_mod.scale_error_pct(bbox, Xl, Yl, grid)
    report.unit_ok = validate_mod.unit_check(Xl)
    return report
