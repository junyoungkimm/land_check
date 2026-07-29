import pytest
from terrain_engine.project import pick_belt


@pytest.mark.parametrize("lon,expected_epsg", [
    (124.71, 5185),   # 백령도 → 서부
    (126.98, 5186),   # 서울 → 중부
    (128.47, 5187),   # 설악산 → 동부
    (130.90, 5188),   # 울릉도 → 동해
    (126.0, 5185),    # 경계 중간(125/127에서 등거리) → min이 앞 belt 선택
])
def test_pick_belt(lon, expected_epsg):
    epsg, cm, warnings = pick_belt(lon)
    assert epsg == expected_epsg
    assert warnings == []


def test_pick_belt_outside_korea_warns():
    epsg, cm, warnings = pick_belt(139.7)  # 도쿄
    assert epsg == 5188  # 가장 가까운 belt로 진행 (스펙 §5: 경고 + 기본값)
    assert len(warnings) == 1
    assert "한국" in warnings[0]
