"""VWorld 2D데이터 API 공통 — 응답 상태 판정. (buildings·cadastre·landcover 공용)

status 3분기: OK=데이터, NOT_FOUND=정상 빈 결과, 그 외(ERROR 등)=조용히 삼키지 않고 raise.
과거엔 세 소스가 `status != "OK": break`로 처리해 INVALID_KEY(키 만료·무효)를
NOT_FOUND(정상 빈 지역)와 구분 못 하고 모델을 통째로 비웠다(A4 백로그).
"""


class VWorldError(RuntimeError):
    """VWorld가 status=ERROR(또는 예상외) 반환 — 대개 키/파라미터 문제. 무음 금지."""


def extract_features(js):
    """VWorld JSON 응답 → features 리스트.

    OK → featureCollection.features(빈 리스트일 수 있음),
    NOT_FOUND → [](그 지역/레이어에 데이터 없음, 정상),
    그 외(ERROR·미지 상태) → VWorldError(코드·메시지 노출).
    """
    resp = js.get("response", {})
    status = resp.get("status")
    if status == "OK":
        return resp["result"]["featureCollection"]["features"]
    if status == "NOT_FOUND":
        return []
    err = resp.get("error") or {}
    raise VWorldError(f"VWorld API status={status} "
                      f"code={err.get('code')} text={err.get('text')}")
