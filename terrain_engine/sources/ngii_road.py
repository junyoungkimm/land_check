"""도로중심선 소스 — NGII 연속수치지형도 도로중심선(N3L_A0020000) → 표준형.

sidewalk(ngii_sidewalk)와 동형: 다운로드 전용 소스(VWorld 오픈마켓 시도별 or 국토정보플랫폼),
pyshp 지연 임포트, .prj WKT에서 EPSG:5179→4326 재투영. marking.py가 차선 마킹 생성에 사용.

표준형: [{"centerline": [(lon,lat), ...], "lanes": int, "width": float, "median": bool}, ...]
좌표는 EPSG:4326 (lon,lat). 마킹 오프셋 계산(미터)은 marking.py가 재투영해 수행.
"""
import os


def load_ngii_road(path, source_epsg=None):
    """NGII 도로중심선 SHP(N3L_A0020000) → 표준 도로 리스트.

    lanes=`rdln`(차로수), width=`rvwd`(도로폭 m), median=(`dvyn`=="CSU001").
    선형(PolyLine)만 사용. 속성 결측/타입오류는 방어적 기본값(lanes 0·width 0·median False).
    좌표계는 곁 .prj(WKT) 우선, 없으면 source_epsg.

    Raises: ImportError(pyshp 미설치) / ValueError(좌표계 불명·지리좌표).
    """
    try:
        import shapefile  # pyshp — 선택 의존성
    except ImportError as e:
        raise ImportError("NGII 도로중심선 로드에는 pyshp 필요 — pip install pyshp") from e
    from pyproj import CRS, Transformer

    base = path[:-4] if path.lower().endswith(".shp") else path
    prj = base + ".prj"
    if os.path.exists(prj):
        with open(prj, encoding="utf-8") as fh:
            src = CRS.from_wkt(fh.read())
    elif source_epsg is not None:
        src = CRS.from_epsg(source_epsg)
    else:
        raise ValueError("도로중심선 좌표계 불명 — .prj 없고 source_epsg 미지정")
    if not src.is_projected:
        raise ValueError(f"도로중심선 원좌표가 투영좌표(미터) 아님({src.name})")
    tf = Transformer.from_crs(src, "EPSG:4326", always_xy=True)

    reader = shapefile.Reader(base)
    fnames = [f[0] for f in reader.fields[1:]]      # DeletionFlag 제외
    idx = {n: i for i, n in enumerate(fnames)}

    def _num(rec, key, default):
        if key not in idx:
            return default
        v = rec[idx[key]]
        try:
            return type(default)(v)
        except (TypeError, ValueError):
            try:                             # dbf가 "4.0" 문자열이면 int("4.0")는 실패 → float 경유
                return type(default)(float(v))
            except (TypeError, ValueError):
                return default

    roads = []
    for sr in reader.iterShapeRecords():
        pts = sr.shape.points
        if len(pts) < 2:
            continue
        lon, lat = tf.transform([p[0] for p in pts], [p[1] for p in pts])
        roads.append({
            "centerline": list(zip(lon, lat)),
            "lanes": _num(sr.record, "rdln", 0),
            "width": _num(sr.record, "rvwd", 0.0),
            "median": (sr.record[idx["dvyn"]] == "CSU001") if "dvyn" in idx else False,
        })
    return roads
