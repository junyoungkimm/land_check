"""보도(sidewalk) 소스 — NGII 연속수치지형도 보도 레이어(A0033320) → 표준 landcover.

sidewalk는 VWorld에 폴리곤이 없어(차도+보도 통짜) 유일 소스가 국토정보플랫폼
연속수치지형도다(로그인+대용량전송 S/W 다운로드, 5m DEM과 같은 플랫폼). 표준 형식은
다른 피복 소스와 동형: [{"class": "sidewalk", "rings": [[(lon,lat), ...], ...]}].
엔진은 sidewalk를 DRAPED로 등록해 도로처럼 크리스프 드레이프 면으로 낸다(landcover.py).

⚠️ 실데이터 도착 전 스캐폴딩 — parse_ngii_sidewalk(표준형식 변환)는 완성·테스트됨.
   load_ngii_sidewalk(파일 리더)는 실제 도엽 포맷을 봐야 확정할 미지값이 있어 스텁이다:
     1) 지오메트리 타입 — 보도가 Polygon인지 LineString(중심선/경계선)인지. 후자면
        폭 속성으로 buffer해 폴리곤화해야 함(parse는 Polygon/MultiPolygon 가정).
     2) 원 좌표계 — 연속수치지형도는 대개 한국 평면직각(EPSG:5186 등)이라
        표준형식(EPSG:4326 경위도)으로 재투영 필요(project.unproject 역방향 또는 pyproj).
     3) 속성/필터 — A0033320(보도)만 선별할 피처 코드 컬럼명.
     4) 리더 의존성 — 현재 .venv에 SHP 리더(geopandas/fiona/pyshp) 미설치. 도착 시 추가.
"""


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


def load_ngii_sidewalk(path):
    """연속수치지형도 보도 파일(path) → 표준 sidewalk landcover.

    ⚠️ 미구현 — 실데이터 도착 시 확정(모듈 docstring의 미지값 1~4 참조). 무언 실패 대신
    명시적 NotImplementedError로 막는다. 도착하면: 파일 읽기 → A0033320 필터 → 필요 시
    폭 buffer로 폴리곤화 → EPSG:4326 재투영 → GeoJSON형 features → parse_ngii_sidewalk.
    """
    raise NotImplementedError(
        "NGII 보도 파일 리더는 실데이터(연속수치지형도 도엽) 도착 후 구현 — "
        "docstring의 미지값(지오메트리 타입·좌표계·속성필터·SHP 리더 의존성) 확정 필요. "
        "지금은 parse_ngii_sidewalk(features)로 표준형식 변환만 가능.")
