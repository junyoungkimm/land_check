"""보도(인도) 소스 — VWorld WFS 수치지형도 인도(lt_l_n3a0033320) → 표준 landcover.

2026-09-29 정정: 기존 `보도구간(lt_c_a4subsidiarysection)`은 실무자가 쓰는 데이터가 아니었다
(정밀도로지도 부분커버, 106건 띄엄띄엄). 실무자는 **수치지형도 인도**를 쓰며, 그게 VWorld WFS
`lt_l_n3a0033320`(도로중심선 lt_l_n3a0020000과 동일 N3A 계열)로 실재한다(라이브 검증: 계림동
인도 102 + 자전거도로 69). 도로변을 따라 조밀 → 실무자 3ds Max 레퍼런스(도로변 얇은 인도 띠)와 일치.
상세 → [[ngii-data-sources]] 2026-09-29 블록.

수치지형도 인도는 **선형(MultiLineString)** 이라 폭 buffer로 얇은 띠 폴리곤을 만든다(실무자 워크플로
'Lines to polygons'와 동형). `widt`=0(대부분)이면 기본폭. 4326 선을 EPSG:5179(미터)에서 buffer 후
4326으로 되돌린다. kind_nm=='인도'만(자전거도로는 실무자 4클래스 밖).

표준 형식은 다른 피복 소스와 동형: [{"class": "sidewalk", "rings": [[(lon,lat), ...], ...]}].
"""
from functools import lru_cache

from shapely.geometry import LineString

from ._vworld import wfs_features

SIDEWALK_LAYER = "lt_l_n3a0033320"   # VWorld WFS 수치지형도 인도(선형, 전국 커버)
_METER_EPSG = "EPSG:5179"            # KGD2002 UTM-K(한국 전역 미터) — buffer용


@lru_cache(maxsize=1)
def _transformers():
    """(4326→5179, 5179→4326) Transformer 쌍 — 호출당 재생성 방지."""
    from pyproj import Transformer
    to_m = Transformer.from_crs("EPSG:4326", _METER_EPSG, always_xy=True)
    to_ll = Transformer.from_crs(_METER_EPSG, "EPSG:4326", always_xy=True)
    return to_m, to_ll


def _line_to_rings(coords, width_m):
    """4326 선 좌표 → 폭 buffer 띠 링(4326). 미터 재투영 후 buffer → 되돌림.

    buffer(width/2)로 선 중심 총폭 width의 띠. 퇴화/빈 결과는 []. MultiPolygon이면 파트별.
    """
    to_m, to_ll = _transformers()
    xs = [pt[0] for pt in coords]
    ys = [pt[1] for pt in coords]
    mx, my = to_m.transform(xs, ys)
    poly = LineString(list(zip(mx, my))).buffer(
        width_m / 2.0, cap_style=2, join_style=2)     # flat cap · mitre join
    if not poly.is_valid:
        poly = poly.buffer(0)
    if poly.is_empty or poly.area < 0.5:
        return []
    parts = poly.geoms if poly.geom_type == "MultiPolygon" else [poly]
    rings = []
    for pg in parts:
        exs, eys = pg.exterior.coords.xy
        lon, lat = to_ll.transform(list(exs), list(eys))
        rings.append(list(zip(lon, lat)))
    return rings


def parse_vworld_sidewalk(features, default_width_m=2.0):
    """WFS GeoJSON features(수치지형도 인도 선형) → [{"class": "sidewalk", "rings": [...]}].

    kind_nm=='인도'만. LineString/MultiLineString을 `widt`(0이면 default_width_m) 폭으로
    buffer해 띠 폴리곤화. 좌표는 이미 EPSG:4326(SRSNAME 지정). 빈 결과는 [].
    """
    rings = []
    for f in features:
        props = f.get("properties") or {}
        if props.get("kind_nm") != "인도":
            continue
        g = f.get("geometry") or {}
        gtype = g.get("type")
        if gtype == "LineString":
            lines = [g["coordinates"]]
        elif gtype == "MultiLineString":
            lines = g["coordinates"]
        else:
            continue
        try:
            width = float(props.get("widt") or 0)
        except (TypeError, ValueError):
            width = 0.0
        w = width if width > 0 else default_width_m
        for coords in lines:
            if len(coords) < 2:
                continue
            if len(coords) >= 4 and coords[0] == coords[-1]:
                # 닫힌 링 = 실제 인도 면 경계 → 그대로 면(오차 0, buffer 유해). 대부분 이 경우.
                rings.append([(pt[0], pt[1]) for pt in coords])
            else:
                # 열린 선(bbox 클립된 링 등, 드묾) → 폭 buffer로 띠 폴리곤화.
                rings.extend(_line_to_rings(coords, w))
    return [{"class": "sidewalk", "rings": rings}] if rings else []


def fetch_vworld_sidewalk(bbox, api_key, max_depth=5):
    """bbox 수치지형도 인도 fetch → 표준 sidewalk landcover(EPSG:4326 rings). (네트워크, API키)

    레이어가 해당 지역에 없으면 빈 리스트(정상). N3A 계열이라 전국 커버(보도구간과 달리).
    max_depth: WFS 1000건 상한 우회용 재귀 타일 분할 한계(_vworld.tile_fetch).
    """
    feats = wfs_features(bbox, api_key, SIDEWALK_LAYER, max_depth)
    return parse_vworld_sidewalk(feats)
