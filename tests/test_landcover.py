"""landcover.classify_faces / split_by_class — 합성 폴리곤, 네트워크 무관."""
import numpy as np
from terrain_engine.landcover import CLASSES, classify_faces, split_by_class
from terrain_engine.mesh import build_mesh
from terrain_engine.project import pick_belt, project_to_local

# conftest BBOX와 동일 지역 (남산). 서/동 절반 분할 경계 = 126.988
BBOX = (126.9800, 37.5450, 126.9960, 37.5560)
WEST = [(126.9800, 37.5450), (126.9880, 37.5450),
        (126.9880, 37.5560), (126.9800, 37.5560)]
EAST = [(126.9880, 37.5450), (126.9960, 37.5450),
        (126.9960, 37.5560), (126.9880, 37.5560)]


def _mesh_and_frame(g=20):
    lons = np.linspace(BBOX[0], BBOX[2], g)
    lats = np.linspace(BBOX[1], BBOX[3], g)
    LO, LA = np.meshgrid(lons, lats)
    epsg, _, _ = pick_belt((BBOX[0] + BBOX[2]) / 2)
    Xl, Yl, origin = project_to_local(LO.ravel(), LA.ravel(), epsg)
    return build_mesh(Xl, Yl, np.zeros(g * g)), epsg, origin


def test_classify_faces_basic_and_ground():
    mesh, epsg, origin = _mesh_and_frame()
    fc, n_polys, warns = classify_faces(
        [{"class": "road", "rings": [WEST]}], mesh, epsg, origin)
    assert len(fc) == len(mesh.faces)
    assert n_polys == 1 and warns == []
    n_road = int((fc == "road").sum())
    n_ground = int((fc == "ground").sum())
    assert n_road > 0 and n_ground > 0            # 서쪽=road, 동쪽=ground
    assert n_road + n_ground == len(mesh.faces)   # 다른 클래스 없음


def test_classify_faces_priority_overlap():
    """road와 green이 같은 영역에 겹치면 우선순위 낮은 road가 이긴다."""
    mesh, epsg, origin = _mesh_and_frame()
    fc, n_polys, _ = classify_faces(
        [{"class": "green", "rings": [WEST]},
         {"class": "road", "rings": [WEST]}], mesh, epsg, origin)
    assert n_polys == 2
    assert int((fc == "road").sum()) > 0
    assert int((fc == "green").sum()) == 0        # 전부 road에 밀림


def test_classify_faces_unknown_class_warns():
    mesh, epsg, origin = _mesh_and_frame()
    fc, n_polys, warns = classify_faces(
        [{"class": "lava", "rings": [WEST]}], mesh, epsg, origin)
    assert n_polys == 0
    assert any("lava" in w for w in warns)
    assert set(fc) == {"ground"}                  # 전부 미분류


def test_classify_faces_invalid_polygon_isolated():
    """일직선(면적 0) 링은 스킵+경고 — 나머지 폴리곤은 정상 분류."""
    mesh, epsg, origin = _mesh_and_frame()
    collinear = [(126.9800, 37.5450), (126.9850, 37.5450), (126.9900, 37.5450)]
    fc, n_polys, warns = classify_faces(
        [{"class": "water", "rings": [collinear, EAST]}], mesh, epsg, origin)
    assert n_polys == 1                           # 무효 1개만 스킵
    assert len(warns) == 1
    assert int((fc == "water").sum()) > 0


def test_classify_faces_nan_ring_isolated():
    """NaN 좌표 링은 해당 폴리곤만 스킵+경고 — 전체 변환은 계속 (스펙 §4)."""
    mesh, epsg, origin = _mesh_and_frame()
    nan_ring = [(126.98, float("nan")), (126.985, 37.55), (126.99, 37.552)]
    fc, n_polys, warns = classify_faces(
        [{"class": "road", "rings": [nan_ring, WEST]}], mesh, epsg, origin)
    assert n_polys == 1                # 유효한 WEST만 수용
    assert len(warns) == 1
    assert int((fc == "road").sum()) > 0


def test_classify_faces_ground_class_rejected():
    """'ground'는 미분류 기본값 — 입력으로 오면 항목 무시+경고."""
    mesh, epsg, origin = _mesh_and_frame()
    fc, n_polys, warns = classify_faces(
        [{"class": "ground", "rings": [WEST]}], mesh, epsg, origin)
    assert n_polys == 0
    assert len(warns) == 1
    assert set(fc) == {"ground"}


def test_classify_faces_bowtie_recovered():
    """자기교차(나비형) 링은 buffer(0)로 복구되어 수용된다 (스펙 §4)."""
    mesh, epsg, origin = _mesh_and_frame()
    # WEST 사각형의 꼭짓점 순서를 꼬아 자기교차 생성 (일직선 아님)
    bowtie = [(126.9800, 37.5450), (126.9880, 37.5560),
              (126.9880, 37.5450), (126.9800, 37.5560)]
    fc, n_polys, warns = classify_faces(
        [{"class": "road", "rings": [bowtie]}], mesh, epsg, origin)
    assert n_polys == 1 and warns == []           # 스킵 아님 — 복구·수용
    assert int((fc == "road").sum()) > 0


def test_classify_faces_short_ring_and_duplicate_class():
    mesh, epsg, origin = _mesh_and_frame()
    fc, n_polys, warns = classify_faces(
        [{"class": "road", "rings": [[(126.98, 37.55)]]},   # <3점 → 스킵
         {"class": "road", "rings": [WEST]},
         {"class": "road", "rings": [EAST]}], mesh, epsg, origin)
    assert n_polys == 2                           # 중복 클래스 항목 병합
    assert len(warns) == 1
    assert set(fc) == {"road"}                    # 동+서 = 전체


def test_classify_faces_all_outside_bbox():
    """전 폴리곤이 지형 밖 → 에러 아님, 전부 ground (스펙 §4)."""
    mesh, epsg, origin = _mesh_and_frame()
    far = [(127.5, 36.5), (127.51, 36.5), (127.51, 36.51), (127.5, 36.51)]
    fc, n_polys, warns = classify_faces(
        [{"class": "road", "rings": [far]}], mesh, epsg, origin)
    assert n_polys == 1 and warns == []           # 폴리곤 자체는 유효·수용
    assert set(fc) == {"ground"}


def test_classes_constant_contract():
    """스펙 §1 클래스·우선순위 계약."""
    order = ["road", "parking", "water", "green", "forest"]
    prios = [CLASSES[c]["priority"] for c in order]
    assert prios == sorted(prios)                 # 표 순서 = 우선순위 순
    assert CLASSES["ground"]["priority"] > max(prios)
    for c in CLASSES.values():
        assert c["color"].startswith("#") and len(c["color"]) == 7
    assert CLASSES["ground"]["color"] == "#bdbab2"   # 도심 포장색(의도적 결정, 흙색서 조정)


def test_split_by_class_preserves_faces():
    """분리된 서브메쉬 면 수 합 = 전체 면 수(보존 불변식), 빈 클래스 생략."""
    mesh, epsg, origin = _mesh_and_frame()
    fc, _, _ = classify_faces(
        [{"class": "road", "rings": [WEST]}], mesh, epsg, origin)
    subs = split_by_class(mesh, fc)
    assert set(subs) == {"road", "ground"}        # parking 등 빈 클래스는 키 없음
    assert sum(len(s.faces) for s in subs.values()) == len(mesh.faces)
    assert len(subs["road"].faces) == int((fc == "road").sum())


def test_draped_classes_contract():
    from terrain_engine.landcover import CLASSES, DRAPED_CLASSES
    assert DRAPED_CLASSES == ("road", "parking", "sidewalk")
    # 드레이프 클래스도 CLASSES에 색·우선순위가 있어야 함(재질색·레이어색 파생)
    for c in DRAPED_CLASSES:
        assert c in CLASSES


def test_sidewalk_class_registered():
    """sidewalk = NGII 보도(A0033320) 대비 스캐폴딩 — DRAPED·밝은 회색(#b5b1a8)."""
    from terrain_engine.landcover import CLASSES, DRAPED_CLASSES
    assert CLASSES["sidewalk"]["color"] == "#b5b1a8"
    assert "sidewalk" in DRAPED_CLASSES
