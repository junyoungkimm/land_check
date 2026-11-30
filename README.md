# land_check — 한국 지형 → 3D / CAD 자동 변환 엔진

> 지도에서 영역을 고르면, 그 땅의 **지형·건물·도로·인도·지적**을 측량 기반 국가 공간데이터로부터
> **3D(OBJ·FBX·SketchUp·3DS) / CAD(DXF)** 모델로 자동 변환하는 파이프라인.
> 건축·토목·조경 설계 실무자가 현황(as-built) 모델을 몇 초 만에 확보하는 것을 목표로 한 개인 프로젝트입니다.
> 웹 데모는 **dothe**라는 이름으로 구현했습니다.

<p align="center">
  <img src="web/public/showcase/model-3d.png" alt="3D 매싱 모델 (광주 계림동)" width="48%" />
  <img src="web/public/showcase/site-plan.png" alt="2D 채색 배치도 (광주 계림동)" width="48%" />
</p>
<p align="center"><sub>동일 영역(광주 계림동)의 자동 생성 결과 — 좌: 3D 매싱 모델, 우: 2D 채색 배치도. 국가 DEM + 공간데이터로 코드가 직접 생성.</sub></p>

---

## 무엇을, 왜

CAD/BIM 설계의 출발점은 거의 항상 **현황 지형·지물**입니다. 그런데 이걸 모으는 건 측량 발주를 하거나,
여러 포털에서 DEM·수치지형도·건물·지적을 따로 받아 수작업으로 좌표 맞추고 메싱하는 지난한 과정이죠.

land_check는 그 전 과정을 하나의 엔진으로 자동화합니다. **영역(bbox) 하나** → 지형 표면 + 건물 매스 +
도로면 + 인도 + 지적 경계 + 차선·도로중심선까지 정합된 단일 모델로, 설계 도구가 바로 읽는 포맷으로 내보냅니다.

처음엔 웹 서비스로 만들었고(지도에서 드래그 → 변환 → 다운로드), **상업화 실사 과정에서 데이터 라이선스 제약을
확인한 뒤 아키텍처를 재설계**했습니다(아래 [의사결정 기록](#의사결정-기록--상업화-실사--피벗) 참조).

---

## 웹 데모 — dothe

사용자 흐름은 단순합니다: **지도에서 영역을 그리고 → 포맷을 고르고 → 변환된 모델을 내려받기.**

<p align="center">
  <img src="docs/assets/landing-full.png" alt="dothe 랜딩 페이지" width="820" />
</p>

**3단계 흐름**

| | 단계 | 설명 |
|---|---|---|
| 01 | 영역 선택 | 지도에서 변환할 영역을 사각형으로 그립니다. |
| 02 | 포맷·옵션 | OBJ·FBX·SketchUp·3DS·STL·DXF 등 필요한 포맷과 해상도를 고릅니다. |
| 03 | 변환·다운로드 | 서버가 모델을 생성하면 zip으로 내려받습니다. |

변환 도구 화면 — 지역/주소 검색, 지도에서 영역 지정, 포맷·옵션 선택:

<p align="center">
  <img src="docs/assets/convert.png" alt="dothe 변환 도구 (/convert)" width="820" />
</p>

<sub>Next.js 16 App Router · MapLibre 지도 · terra-draw 영역 드로우 · 지역/주소 검색(지오코딩) · same-origin 프록시로 백엔드 URL·API 키 은닉.</sub>

---

## 풀어낸 문제들 (엔지니어링 하이라이트)

이 프로젝트의 핵심은 "API 몇 개 붙이기"가 아니라, 측량 데이터를 **실제로 쓸 수 있는 메시**로 만드는 과정의
지저분한 디테일들이었습니다.

- **좌표 투영 / 지형 정합** — 한국 국가 좌표계(EPSG:5179, 중부원점 TM)의 벡터 레이어를 WGS84로,
  다시 로컬 미터 좌표로 투영하고 DEM(terrarium/국가 DEM)을 샘플링해 지형 TIN 위에 모든 지물을 올립니다.
  위성 영상 오버레이로 투영 오프셋 0 교차검증.

- **드레이프 vs. 평탄 슬래브** — 도로·인도·피복 폴리곤을 지형 곡면에 투영(드레이프)하거나 평탄 슬래브로
  압출. 도심은 평탄, 산지는 드레이프가 자연스러워 대상지 특성에 따른 자동 분기를 설계.

- **레이어 carve / 우선순위 합성** — 겹치는 지물(도로가 피복·건물 위, 인도가 도로 옆)을 우선순위 기반으로
  상호 클리핑하고, 연석(curb)을 0.15m 들어 올리고, 폴리곤 손실 가드로 조각 유실을 방지.

- **면 정리 (face-cleanup)** — 메싱이 쏟아내는 과도한 공면(coplanar) 삼각형을 n-gon으로 병합.
  **18만 삼각형 → 4.9만 면(약 73%↓)**, 평면성 게이트 1cm, 순진한 구현의 163s를 0.5s로 최적화.
  실무자의 "선 정리" 피드백에서 출발한 작업.

- **다중 포맷 export, 외부 의존 최소화** — OBJ·DXF는 순수 파이썬(`ezdxf` / 직접 작성),
  **`.3ds`는 trimesh·Blender 모두 미지원임을 실측 확인한 뒤 순수 파이썬 바이너리 라이터를 직접 구현**,
  SketchUp(`.skp`)은 `openskp`, FBX는 헤드리스 Blender. 포맷 간 단위·축(미터·Z-up) 파리티 유지.

- **"거짓 아티팩트" 검증 규율** — 가장 값진 교훈. 나이브한 Blender/trimesh import가 *멀쩡한* 지오메트리에
  유령 결함(오목 n-gon의 부채꼴 재삼각분할 얼룩, 그림자 파편)을 만들어 "눈으로 확인"을 속인다는 걸 발견.
  → 렌더 QA 스크립트로 Triangulate(BEAUTY) + 셰이딩을 표준화하고, **라이브 공간데이터 API를 치는 `verify_*`
  스크립트를 회귀 게이트**로 삼아 "보이는 것"과 "실제 데이터"를 분리 검증.

---

## 아키텍처

```
영역 선택 (bbox)
   │
   ▼
 fetch     공간정보 WFS(건물·지적·피복·도로면·인도·도로중심선) + DEM(terrarium / 국가 DEM)
   │
   ▼
 project   EPSG:5179 → WGS84 → 로컬 미터 좌표
   │
   ▼
 mesh      지형 TIN + 레이어 폴리곤
   │
   ▼
 compose   드레이프 / 평탄 슬래브 · carve · 연석 리프트 · 우선순위 합성
   │
   ▼
 cleanup   공면 삼각형 → n-gon 병합 (face-cleanup)
   │
   ▼
 export    OBJ · FBX · SKP · 3DS · DXF
```

제품화 레이어로 엔진을 감싼 **비동기 백엔드**와 **웹 프론트**도 구현했습니다.

| 경로 | 내용 |
|---|---|
| `terrain_engine/` | 핵심 변환 엔진 — fetch→project→mesh→compose→cleanup→export. 외부 의존 최소. |
| `service/` | 변환 백엔드 API — FastAPI 비동기, ProcessPoolExecutor(참 병렬) fetch+convert, 소스/결과 파일 캐시. |
| `web/` | 웹 프론트(dothe) — Next.js 16(App Router) · TS · Tailwind v4 · shadcn · MapLibre. 랜딩 + 지도 영역 선택 변환툴. |
| `poc/` | 영속 검증·렌더 스크립트 (`verify_*`, `render_*`) — 라이브 공간데이터 게이트. |
| `docs/` | 기술 조사 기록 · 배포 가이드(`DEPLOY.md`). |

**기술 스택**
`Python` · `shapely` · `rasterio` · `pyproj` · `trimesh` · `numpy/scipy` · `ezdxf` · `Blender`(헤드리스) ·
`FastAPI` · `Next.js 16` · `React 19` · `TypeScript` · `Tailwind v4` · `shadcn/ui` · `MapLibre GL` · `terra-draw` · `Docker`

**검증**: 엔진·백엔드 단위/통합 테스트 + 웹 유닛·Playwright e2e + 실제 공간데이터 API를 치는 라이브 `verify_*` 스크립트.

---

## 의사결정 기록 — 상업화 실사 → 피벗

처음 목표는 국가 공개 공간데이터를 API로 받아 자동 변환해 주는 **유료 웹서비스**였고, 엔진·백엔드·프론트·
컨테이너 배포까지 동작하는 프로토타입을 완성했습니다.

상업화를 준비하며 데이터 이용 조건을 실사한 결과(국토지리정보원에 데이터 이용 조건을 질의하는 등),
**공개 공간데이터 API를 상업 서비스에서 호출하는 것은 운영기관의 별도 동의가 필요**하다는 판단에 이르렀습니다.
자유로운 상업적 재배포가 보장되는 라이선스가 아니었던 것이죠.

그래서 규제를 피해 가는 대신 **규제에 맞게 아키텍처를 다시 설계**했습니다:
사용자가 *본인이 적법하게 보유한* 수치지형도 데이터를 올리면 **로컬에서 변환**하는 **데스크톱 앱 + 사용자별
라이선스** 모델로 전환. 데이터가 서버로 나가지도, 국가 API를 상업 호출하지도 않습니다. (동종 경쟁 제품도 같은
데스크톱 방식을 택하고 있음을 확인.)

> 엔진 자체(투영·메싱·합성·export)는 소스와 무관하게 재사용되며, 이 레포는 그 엔진과 웹 서비스 프로토타입
> 단계를 담고 있습니다.

---

## 로컬 실행

```bash
git clone https://github.com/junyoungkimm/land_check.git && cd land_check

# 1) 파이썬 엔진 (Python 3.9+)
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2) 웹 프론트
cd web && npm install && cd ..

# 3) 키 (레포에 없음 — 각자 설정. 아래 데이터 출처 주의 참고)
export VWORLD_KEY=<vworld.kr 발급 키>
cp web/.env.example web/.env.local
```
선택 의존: **Blender**(FBX export) · **openskp**(SKP export) — 없으면 해당 포맷만 스킵.

```bash
cd web && npm run dev                                   # 웹 (랜딩 + 변환툴, :3000)
.venv/bin/uvicorn --factory service.app:create_app      # 변환 백엔드 API
VWORLD_KEY=$VWORLD_KEY .venv/bin/python poc/verify_city.py   # 엔진 라이브 검증 (네트워크 필요)
```

데모 대상지: 광주 계림동 `bbox=(126.9155, 35.1589, 126.9265, 35.1679)`.

---

## 데이터 출처 & 라이선스 주의

- 지형·지물 벡터는 **국가 공간정보 오픈플랫폼(VWorld)**, 표고는 **terrarium / 국가 DEM**을 사용합니다.
- 이 레포에는 **API 키도, 원시 국가 데이터(DEM·수치지형도)도 포함되어 있지 않습니다** — 전부 gitignore.
  쇼케이스 이미지만 재생성 가능한 산출물로 커밋돼 있습니다.
- 국가 데이터의 **상업적 이용은 운영기관의 이용 조건을 따릅니다.** 이 레포는 **학습·포트폴리오 목적의
  비상업 공개**이며, 그대로 상업 서비스로 운영하는 용도가 아닙니다(위 [의사결정 기록](#의사결정-기록--상업화-실사--피벗) 및 [`LICENSE`](LICENSE) 참조).
