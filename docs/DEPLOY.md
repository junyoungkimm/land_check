# land_check 데모 배포 가이드

> 무료 데모를 **국내 리전 VM**에 올리는 절차. S4 Plan C 아티팩트(`docker-compose.yml`·`Dockerfile`·`web/Dockerfile`) 기반.
>
> **✅ = 로컬 E2E로 검증된 경로** · **⚠️ = 권장(아직 미검증) 설정**
>
> 재현 verify: `poc/verify_compose_e2e.py`

---

## 0. 한눈에

VM에 Docker 깔고 → repo clone → `.env`에 VWorld 키 → **`docker compose up -d --build`** 한 번. 끝.
나머지(도메인·HTTPS·재시작 정책)는 "공개 품질"용 추가 단계(§4~5).

```
[사용자 브라우저] ──HTTPS──▶ (리버스 프록시) ──▶ web:3000 (Next) ──내부망──▶ converter:8000 (FastAPI+Blender)
                                                                              └─▶ VWorld / terrarium (런타임 fetch)
```
- **web만 외부 공개**, converter는 내부망(키·백엔드 은닉).
- 데모는 **로그인 없음**(`AUTH_UI_ENABLED=false`) + **FilesystemBlobStore**(로컬 볼륨 캐시, S3·DB 불필요).

---

## 1. 요구사항

| 항목 | 값 | 비고 |
|---|---|---|
| VM 아키 | **linux/amd64 (x86_64)** | converter가 `platform: linux/amd64` 고정(GIS wheel). arm64 VM은 §6 참고 |
| 리전 | **국내**(토종 or 서울) | 측량성과 국외반출 규제. 추천 **NCP 2vCPU/8GB ~월8.5만** |
| 사양 | 2 vCPU / 8 GB | 변환=메모리병목 ~0.7GB/건 → 동시 수십 건 여유 |
| 디스크 | **≥ 20 GB** | 이미지 converter ~2.5GB + web ~0.4GB + 빌드캐시 + OS |
| 런타임 | Docker Engine + Compose v2 | |
| 키 | `VWORLD_KEY` | 서버사이드 전용 |
| (공개 품질) | 도메인 1개 | HTTPS용(§4-2) |

**규제/보안 메모**: 파이프라인은 100% 온디맨드(사전 다운로드 국가데이터 없음) — VWorld/terrarium를 런타임에 fetch하고 모든 처리가 국내 VM 안에서 끝남. 리포엔 비밀·원시데이터 없음(`.env` gitignore). **상용(유료) 전환은 VWorld 상업 라이선스 확인 후**(데모=무료/비상업엔 무관).

---

## 2. VM 1회 준비

### 2-1. Docker 설치 (Ubuntu 기준)
```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER   # 적용하려면 재로그인
docker compose version          # v2 확인
```

### 2-2. 리포 clone (private)
SSH 배포키 또는 PAT(개인 액세스 토큰) 필요.
```bash
git clone https://github.com/junyoungkimm/land_check.git
cd land_check
```

### 2-3. `.env` 작성 (실 키 — 커밋 안 됨, gitignore)
```bash
cp .env.example .env
# .env 편집: VWORLD_KEY=<발급받은 실제 키>
```

---

## 3. 기동 ✅

```bash
docker compose up -d --build
```
- **첫 빌드는 수 분**(blender apt + GIS wheel + next build). **amd64 VM이라 네이티브** → 로컬 맥 에뮬레이션(80s 변환)보다 빠름(네이티브 ~33s).
- 확인:
```bash
docker compose ps                          # converter·web 둘 다 Up
curl -sf -o /dev/null -w "%{http_code}\n" http://localhost:3000/   # 200
```
- 브라우저: `http://<VM-공인IP>:3000` (방화벽에서 3000 열었을 때 — §4-1)

> 여기까지가 **로컬 E2E로 검증된 경로**(계림동 전 9포맷 변환 13/13 PASS·캐시영속·에러0). `poc/verify_compose_e2e.py`로 VM에서도 재확인 가능:
> ```bash
> BASE=http://localhost:3000 python3 poc/verify_compose_e2e.py
> ```

---

## 4. 외부 공개 (공개 품질)

### 4-1. 방화벽 / 보안그룹
- **빠른 데모**: `3000/tcp` 인바운드 허용 → `http://IP:3000`
- **권장**: `80`·`443`만 열고 리버스 프록시 뒤에 web 두기(3000은 외부 미노출)

### 4-2. 도메인 + HTTPS ⚠️ (권장, 미검증 — 설정 예시)
**왜 필요**: 지도의 **"현재위치"(geolocation)** 기능은 브라우저 보안컨텍스트(**HTTPS**) 필수.
`http://IP`에선 그 버튼만 동작 안 함(지도·검색·드로우·변환·다운로드는 HTTP에서도 OK).

최소설정 = **Caddy 리버스 프록시**(자동 Let's Encrypt TLS). 아래 2파일 추가 후 override로 기동:

`Caddyfile`:
```
demo.example.com {
    reverse_proxy web:3000
}
```

`docker-compose.prod.yml` (override):
```yaml
services:
  caddy:
    image: caddy:2
    restart: unless-stopped
    ports: ["80:80", "443:443"]
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile
      - caddy-data:/data
    depends_on: [web]
  web:
    restart: unless-stopped
  converter:
    restart: unless-stopped
volumes:
  caddy-data:
```
```bash
# DNS: demo.example.com → VM 공인IP (A레코드) 선행. 방화벽은 80·443만.
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```
> ⚠️ 이 Caddy 구성은 문서상 권장안이며 아직 실배포로 검증하지 않음. 첫 배포 때 TLS 발급·프록시 경로 확인 필요.

---

## 5. 운영

| 작업 | 명령 |
|---|---|
| 로그 | `docker compose logs -f web` / `... converter` |
| 상태 | `docker compose ps` |
| 업데이트 | `git pull && docker compose up -d --build` |
| 재시작 | `docker compose restart` |
| 중지(볼륨 유지) | `docker compose down` |
| 중지(캐시까지 삭제) | `docker compose down -v` |

- **재시작 정책**: `docker-compose.yml`의 converter·web에 `restart: unless-stopped` **포함됨** → VM 재부팅·컨테이너 크래시 시 자동 복구.
- **캐시 볼륨 `converter-cache`**: 소스·결과 zip 캐시. 결정적 엔진이라 날아가도 재변환으로 복구 → **백업 불필요**.
- **DB·S3 없음**: 데모는 로컬 볼륨만. 상태랄 게 없어 운영 단순.

---

## 6. 트러블슈팅

| 증상 | 원인 / 해결 |
|---|---|
| `set VWORLD_KEY in .env` 거부 | `.env`에 `VWORLD_KEY` 비어있음 → 실 키 채우기 |
| `A GDAL API version must be specified` 빌드 실패 | **arm64 빌드**에서 발생(rasterio aarch64 wheel 부재). amd64 VM이면 안 남(converter가 amd64 고정). arm64 VM(Graviton/Ampere)이면 에뮬레이션 켜거나 amd64 VM 사용 |
| fbx가 zip에 없음 | converter 이미지에 `blender`+`python3-numpy` 포함(Dockerfile). 정상 빌드면 문제없음. 로그에 "No module named numpy" 있으면 이미지 재빌드 |
| 포트 3000 충돌 | `docker-compose.yml`의 `web` ports를 `"8080:3000"` 등으로 변경 |
| 변환이 느림/타임아웃 | amd64 네이티브면 ~33s. 과대 bbox(>0.2°)는 400 거부(정상 가드) |
| (로컬 맥) 기동 직후 web 연결 안 됨 | **에뮬 amd64 콜드스타트 지연**(서버가 Ready 찍고도 QUIC/accept까지 수십 초). 잠시 후 재시도. **네이티브 amd64 VM엔 없음** |

> **검증 이력**: 양쪽 컨테이너 **amd64(=배포 VM 아키)** 로 전 9포맷 E2E 13/13·sharp(next/image) 최적화·캐시영속·네거티브 400 전부 PASS(`poc/verify_compose_e2e.py`).

---

## 7. 상용 전환 시 (데모 이후 · 별도 작업)

- **VWorld 상업 라이선스** 확인 — 상용 GO/NO-GO (공식 문의 영역).
- **배경지도**: 데모=OSM 폴백. VWorld 타일 쓰려면 `NEXT_PUBLIC_MAP_TILE_URL`·`NEXT_PUBLIC_MAP_ATTRIBUTION`를 **web 빌드 시점**에 주입(build arg) → 이미지 재빌드. ⚠️ `NEXT_PUBLIC_*`는 런타임 env로 안 바뀜.
- **로그인·결제**: S5 (`web/lib/auth.tsx` seam 3함수 교체, `AUTH_UI_ENABLED` on).
- **잡 영속**: Plan B — Postgres 잡 스토어(재시작 생존·멀티인스턴스).
- **멀티인스턴스/S3**: `S3_BUCKET` 등 env 주면 FilesystemBlobStore → S3BlobStore 자동 전환(converter 복제 시 캐시 공유). 코드는 이미 지원(Plan A).
