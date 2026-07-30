import numpy as np
from terrain_engine.cadastre import project_parcels
from tests.conftest import SYN_CADASTRE


def test_project_parcels_basic():
    res, warns = project_parcels(SYN_CADASTRE, 5186, (0.0, 0.0),
                                 lambda lon, lat: 50.0, densify_m=5.0)
    assert len(res) == 2 and warns == []
    r = res[0]
    assert r["jibun"] == "31-8대"
    assert len(r["boundary_2d"]) == len(SYN_CADASTRE[0]["boundary"])
    assert len(r["drape_3d"][0]) == 3       # (x, y, z)


def test_densify_increases_points():
    # 긴 경계(약 88m) → 5m 간격이면 점이 원본보다 훨씬 많아짐
    res, _ = project_parcels(SYN_CADASTRE, 5186, (0.0, 0.0),
                             lambda lon, lat: 50.0, densify_m=5.0)
    assert len(res[0]["drape_3d"]) > len(SYN_CADASTRE[0]["boundary"])


def test_drape_z_follows_terrain_plus_offset():
    elev = lambda lon, lat: 50.0
    res, _ = project_parcels(SYN_CADASTRE, 5186, (0.0, 0.0), elev, densify_m=5.0)
    zs = [p[2] for p in res[0]["drape_3d"]]
    assert all(np.isclose(z, 50.5) for z in zs)   # 지형 50 + 0.5m 오프셋


def test_drape_forms_closed_loop():
    res, _ = project_parcels(SYN_CADASTRE, 5186, (0.0, 0.0),
                             lambda lon, lat: 50.0, densify_m=5.0)
    d = res[0]["drape_3d"]
    assert np.allclose(d[0][:2], d[-1][:2])   # xy 시작 == 끝 (닫힌 루프)
