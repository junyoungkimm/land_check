"""보도(sidewalk) 소스 — NGII 연속수치지형도 보도 레이어(N3L_A0033320) → 표준 landcover.

sidewalk는 VWorld에 폴리곤이 없어(차도+보도 통짜) 유일 소스가 국토정보플랫폼
연속수치지형도다. 표준 형식은 다른 피복 소스와 동형:
[{"class": "sidewalk", "rings": [[(lon,lat), ...], ...]}]. 엔진은 sidewalk를 DRAPED로
등록해 도로처럼 크리스프 드레이프 면으로 낸다(landcover.py).

★ 실데이터(계림동 도엽, 2026-09-07)로 확정된 포맷:
  - 지오메트리 = 선형(PolyLine). 열린 선(보도 경계·중심)과 닫힌 링(면 외곽) 혼재.
  - 원 좌표계 = EPSG:5179(KGD2002 UTM-K, 미터). → 4326으로 재투영(.prj WKT에서 읽음).
  - 폭 = 속성 `widt`(m). 일부는 0(닫힌 링/미입력). 열린 선은 widt/2로 buffer(0이면 기본폭),
    닫힌 링은 그 자체를 면 외곽으로 사용.
  - 리더 = pyshp(선택 의존성, 지연 임포트).
"""
import os


def parse_ngii_sidewalk(features):
    """GeoJSON형 features → [{"class": "sidewalk", "rings": [...]}] (표준 형식, 최대 1항목).

    Polygon/MultiPolygon 외곽 링만(홀 무시 — 다른 피복 소스와 동일). 빈 결과는 [].
    좌표는 이미 EPSG:4326 (lon, lat)여야 한다(재투영은 load 단계 책임).
    """
    rings = []
    for f in features:
        g = f.get("geometry", {})
        if g.get("type") == "Polygon":
            rs = [g["coordinates"][0]]
        elif g.get("type") == "MultiPolygon":
            rs = [poly[0] for poly in g["coordinates"]]
        else:
            continue
        rings.extend([[(pt[0], pt[1]) for pt in r] for r in rs])
    return [{"class": "sidewalk", "rings": rings}] if rings else []


def load_ngii_sidewalk(path, default_width_m=2.0, source_epsg=None):
    """NGII 보도 SHP(N3L_A0033320) → 표준 sidewalk landcover(EPSG:4326 rings).

    선형 보도를 폭(`widt`)으로 buffer해 폴리곤화(원좌표=미터에서 buffer 후 4326 재투영).
    닫힌 링은 면 외곽으로 직접 사용. path=.shp 경로(또는 확장자 없는 베이스).
    좌표계는 곁 .prj(WKT) 우선, 없으면 source_epsg. 순수 함수(네트워크 무관).

    Raises: ImportError(pyshp 미설치) / ValueError(좌표계 불명·지리좌표).
    """
    try:
        import shapefile  # pyshp — 선택 의존성
    except ImportError as e:
        raise ImportError("NGII 보도 로드에는 pyshp 필요 — pip install pyshp") from e
    from pyproj import CRS, Transformer
    from shapely.geometry import LineString, Polygon

    base = path[:-4] if path.lower().endswith(".shp") else path
    prj = base + ".prj"
    if os.path.exists(prj):
        with open(prj, encoding="utf-8") as fh:
            src = CRS.from_wkt(fh.read())
    elif source_epsg is not None:
        src = CRS.from_epsg(source_epsg)
    else:
        raise ValueError("보도 좌표계 불명 — .prj 없고 source_epsg 미지정")
    if not src.is_projected:                      # buffer는 미터 전제
        raise ValueError(f"보도 원좌표가 투영좌표(미터) 아님({src.name}) — buffer 불가")
    tf = Transformer.from_crs(src, "EPSG:4326", always_xy=True)

    reader = shapefile.Reader(base)
    fnames = [f[0] for f in reader.fields[1:]]    # DeletionFlag 제외
    wi = fnames.index("widt") if "widt" in fnames else None

    rings = []
    for sr in reader.iterShapeRecords():
        pts = sr.shape.points
        if len(pts) < 2:
            continue
        width = 0.0
        if wi is not None:
            try:
                width = float(sr.record[wi])
            except (TypeError, ValueError):
                width = 0.0
        if len(pts) >= 4 and pts[0] == pts[-1]:   # 닫힌 링 → 면 외곽 직접
            poly = Polygon(pts)
        else:                                     # 열린 선 → 폭 buffer(0이면 기본폭)
            w = width if width > 0 else default_width_m
            poly = LineString(pts).buffer(w / 2.0, cap_style=2, join_style=2)
        if not poly.is_valid:
            poly = poly.buffer(0)
        if poly.is_empty or poly.area < 0.5:
            continue
        parts = poly.geoms if poly.geom_type == "MultiPolygon" else [poly]
        for pg in parts:
            xs, ys = pg.exterior.coords.xy
            lon, lat = tf.transform(list(xs), list(ys))
            rings.append(list(zip(lon, lat)))
    return [{"class": "sidewalk", "rings": rings}] if rings else []
