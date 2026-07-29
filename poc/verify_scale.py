"""
축척 검증 (핵심 리스크 집중 테스트) — 전국 여러 위치에서 좌표변환의 축척오차 확인.

축척 정확도는 고도/메쉬와 무관하게 '좌표변환'만의 성질이므로, DEM 없이
전국 대표 지점들의 BBox를 변환해 투영거리 vs 실제 측지거리 오차를 측정한다.
설계의 'belt 자동선택'이 전국에서 <0.1%를 유지하는지, 그리고 belt를 틀리면
어떻게 되는지(왜 자동선택이 필요한지)를 함께 보인다.
"""
import math
from pyproj import Transformer, Geod

GEOD = Geod(ellps="WGS84")

# 한국 평면직각좌표계 belt: (EPSG, 중앙자오선 경도)
BELTS = [(5185, 125.0), (5186, 127.0), (5187, 129.0), (5188, 131.0)]


def pick_belt(lon_center):
    """BBox 중심 경도로 가장 가까운 중앙자오선의 belt 선택."""
    return min(BELTS, key=lambda b: abs(b[1] - lon_center))


def scale_error(bbox, epsg):
    """주어진 belt(epsg)로 BBox 변환 시 동-서/남-북 변의 축척오차(%) 반환."""
    lon_min, lat_min, lon_max, lat_max = bbox
    tf = Transformer.from_crs("EPSG:4326", f"EPSG:{epsg}", always_xy=True)
    # 코너 변환
    x00, y00 = tf.transform(lon_min, lat_min)
    x10, y10 = tf.transform(lon_max, lat_min)
    x01, y01 = tf.transform(lon_min, lat_max)
    proj_EW = math.hypot(x10 - x00, y10 - y00)
    proj_NS = math.hypot(x01 - x00, y01 - y00)
    _, _, geo_EW = GEOD.inv(lon_min, lat_min, lon_max, lat_min)
    _, _, geo_NS = GEOD.inv(lon_min, lat_min, lon_min, lat_max)
    err_EW = (proj_EW - geo_EW) / geo_EW * 100
    err_NS = (proj_NS - geo_NS) / geo_NS * 100
    return err_EW, err_NS


# 전국 대표 테스트 지점 (약 1.4km x 1.2km BBox)
D_LON, D_LAT = 0.016, 0.011
SITES = [
    ("백령도 (124.7E, 서부belt)",     124.70, 37.96),
    ("인천/서해안 (126.6E)",          126.60, 37.45),
    ("서울 남산 (127.0E, 중앙자오선)", 126.98, 37.55),
    ("대구 (128.6E)",                128.60, 35.87),
    ("강릉/동해안 (128.9E)",          128.90, 37.75),
    ("울릉도 (130.9E)",               130.90, 37.50),
]

print("=" * 78)
print("전국 축척 검증 — belt 자동선택 적용")
print("=" * 78)
print(f"{'지점':<28}{'belt':>7}{'동서오차':>12}{'남북오차':>12}{'판정':>8}")
print("-" * 78)
worst = 0.0
for name, lon, lat in SITES:
    bbox = (lon - D_LON / 2, lat - D_LAT / 2, lon + D_LON / 2, lat + D_LAT / 2)
    epsg, cm = pick_belt(lon)
    eEW, eNS = scale_error(bbox, epsg)
    w = max(abs(eEW), abs(eNS))
    worst = max(worst, w)
    verdict = "PASS" if w < 0.1 else "FAIL"
    print(f"{name:<28}{epsg:>7}{eEW:>11.4f}%{eNS:>11.4f}%{verdict:>8}")

print("-" * 78)
print(f"전국 최대 축척오차: {worst:.4f}%  ->  "
      f"{'전 지점 PASS (<0.1%)' if worst < 0.1 else 'FAIL'}")

# belt를 '틀리게' 썼을 때 — 왜 자동선택이 필요한가
print("\n" + "=" * 78)
print("[대조] belt를 틀리면? 울릉도(130.9E)를 서울 belt(5186, CM 127E)로 변환")
print("=" * 78)
lon, lat = 130.90, 37.50
bbox = (lon - D_LON / 2, lat - D_LAT / 2, lon + D_LON / 2, lat + D_LAT / 2)
eEW_wrong, eNS_wrong = scale_error(bbox, 5186)          # 틀린 belt
eEW_ok, eNS_ok = scale_error(bbox, 5188)                # 맞는 belt
print(f"  틀린 belt(5186): 동서오차 {eEW_wrong:+.3f}%  (거리 왜곡 큼)")
print(f"  맞는 belt(5188): 동서오차 {eEW_ok:+.3f}%  (정상)")
d_km = abs(eEW_wrong) / 100 * 1.4  # 1.4km 변에서 실제 어긋나는 거리
print(f"  => 틀린 belt면 1.4km 구간에서 약 {d_km*1000:.0f}m 어긋남. belt 자동선택이 필수인 이유.")
