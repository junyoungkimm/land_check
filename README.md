# land_check

한국 국가 공인 공간데이터(VWorld)로 지도에서 영역을 선택하면 **지형·건물·도로·인도·지적**을
**3D(OBJ·FBX·SketchUp·3DS) / CAD(DXF)** 파일로 자동 변환하는 국내 SaaS. (대한민국 국토·국내 사용자·국내 리전 한정)

## 구조
| 경로 | 내용 |
|---|---|
| `terrain_engine/` | 핵심 변환 엔진 (fetch→project→mesh→drape/slab→export). 외부 의존 최소. |
| `service/` | S1 변환 백엔드 API (FastAPI 비동기, ProcessPoolExecutor, 소스/결과 파일 캐시). |
| `web/` | S2 웹 프론트 (Next.js 16 App Router · TS · Tailwind v4 · shadcn · MapLibre). 랜딩 + `/convert`. |
| `poc/` | 영속 검증·렌더 스크립트 (`verify_*`, `render_*`). 라이브 VWorld 게이트. |
| `docs/TODO.md` | 남은 할 일(living TODO) — 진행 상황·우선순위의 단일 출처. |

## 다른 컴퓨터에서 셋업
```bash
git clone <this-repo> land_check && cd land_check

# 1) 파이썬 엔진 (Python 3.9+)
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2) 웹 프론트
cd web && npm install && cd ..

# 3) 비밀 키 (레포에 없음 — 각자 설정)
export VWORLD_KEY=<vworld.kr 발급 키>   # 엔진·poc·백엔드 fetch에 사용
cp web/.env.example web/.env.local      # 필요 값 채우기 (VWORLD_KEY 등)
```
선택 의존: **Blender**(FBX export) · **openskp**(SKP export). 없으면 해당 포맷만 스킵.

## 실행
```bash
# 웹 (랜딩 + 변환툴, :3000)
cd web && npm run dev

# S1 변환 API (팩토리)
.venv/bin/uvicorn --factory service.app:create_app

# 엔진 라이브 검증 (VWORLD_KEY 필요, 네트워크)
VWORLD_KEY=$VWORLD_KEY .venv/bin/python poc/verify_city.py

# 웹 테스트
cd web && npm run test && npm run e2e
```

## 레포에 올라가지 않는 것 (git 무시)
- **API 키·`.env*.local`** — 각 머신에서 설정.
- **원시 국가 데이터** `data/`(DEM·수치지형도, 측량성과·대용량) — 파이프라인은 VWorld/terrarium **API로 fetch**하므로 보통 불필요.
- **생성 산출물** `poc/out*/`(렌더·변환 결과), `.venv/`, `web/node_modules/`, `web/.next/`.

데모 대상지: 광주 계림동 `bbox=(126.9155,35.1589,126.9265,35.1679)`.
