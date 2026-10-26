"""bbox+key → 전 레이어 fetch(소스 캐시 경유). 엔진 sources 얇은 래퍼.

벡터 레이어는 JSON으로, DEM은 tif로 소스키 디렉터리에 캐시. 정확 키 일치 재사용.
네트워크 fetch는 _fetch_layers에 격리 → 테스트는 이것만 주입 교체.
"""
import json
import os

from . import cache
from terrain_engine.sources.terrarium import fetch_terrarium
from terrain_engine.sources.vworld_buildings import fetch_vworld_buildings
from terrain_engine.sources.vworld_cadastre import fetch_vworld_cadastre
from terrain_engine.sources.vworld_landcover import (derive_landcover_from_cadastre,
                                                     fetch_vworld_landcover)
from terrain_engine.sources.vworld_road import fetch_vworld_road
from terrain_engine.sources.vworld_road_surface import fetch_vworld_road_surface
from terrain_engine.sources.vworld_sidewalk import fetch_vworld_sidewalk


def _fetch_layers(bbox, key, dem_path):
    """실 네트워크 fetch(VWorld + terrarium). 테스트에서 monkeypatch로 교체되는 경계."""
    fetch_terrarium(tuple(bbox), dem_path)
    cad = fetch_vworld_cadastre(bbox, key)
    landcover = (fetch_vworld_landcover(bbox, key)
                 + fetch_vworld_road_surface(bbox, key)
                 + derive_landcover_from_cadastre(cad)
                 + fetch_vworld_sidewalk(bbox, key))
    return {
        "buildings": fetch_vworld_buildings(bbox, key),
        "cadastre": cad,
        "landcover": landcover,
        "roads": fetch_vworld_road(bbox, key),
    }


def fetch_all(bbox, key, store, stage_dir):
    """소스 캐시(blob store) 경유 전 레이어 fetch → {buildings,cadastre,landcover,roads,dem_path}.

    DEM(tif)은 rasterio가 경로로 읽으므로 stage_dir에 로컬 스테이징한다.
    """
    skey = cache.source_key(bbox)
    meta_key = f"sources/{skey}/layers.json"
    dem_key = f"sources/{skey}/dem.tif"
    os.makedirs(stage_dir, exist_ok=True)
    local_dem = os.path.join(stage_dir, "dem.tif")

    if store.exists(meta_key) and store.exists(dem_key):     # 캐시 히트
        layers = json.loads(store.get_bytes(meta_key))
        store.get_to_file(dem_key, local_dem)
    else:
        layers = _fetch_layers(bbox, key, local_dem)         # local_dem 기록
        store.put_file(dem_key, local_dem)                   # DEM 먼저
        store.put_bytes(meta_key, json.dumps(layers).encode())  # meta=커밋 마커
    layers = dict(layers)
    layers["dem_path"] = local_dem
    return layers
