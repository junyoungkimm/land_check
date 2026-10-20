"""도로 면(실측) 소스 — VWorld WFS 수치지형도 도로경계면(lt_c_n3a0010000) → 표준 landcover.

도시계획시설 도로(upisuq151)는 도시지역에만 지정돼 산지·섬·이면도로가 빈다. 수치지형도 실측
도로경계면은 전국 완전 커버(측량). 인도(lt_l_n3a0033320)·도로중심선(lt_l_n3a0020000)과 동일
N3A 계열·동일 WFS. 파싱은 vworld_landcover.parse_vworld_landcover(Polygon/MultiPolygon 외곽링) 재사용.
"""
from . import _vworld   # 모듈 import 유지(from ._vworld import wfs_features 금지) — 테스트가 _vworld.wfs_features를 monkeypatch
from .vworld_landcover import parse_vworld_landcover

ROAD_SURFACE_LAYER = "lt_c_n3a0010000"   # VWorld WFS 수치지형도 실측 도로경계면(전국)


def fetch_vworld_road_surface(bbox, api_key, max_depth=5):
    """bbox 실측 도로경계면 fetch → 표준 landcover([{"class":"road","rings":[...]}]). (네트워크, API키)

    레이어가 해당 지역에 없으면 빈 리스트(정상). N3A 계열이라 전국 커버.
    max_depth: WFS 1000건 상한 우회용 재귀 타일 분할 한계(_vworld.tile_fetch).
    """
    feats = _vworld.wfs_features(bbox, api_key, ROAD_SURFACE_LAYER, max_depth)
    return parse_vworld_landcover(feats, "road")
