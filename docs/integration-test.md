# 통합 시험 기록

팀 전체 구성(앱 · 목업 API · Spring · 모델 서비스)을 한 PC에서 함께 띄워 확인한 기록. 최신 기록을 위에 쓴다.

---

## 2026-12-05 · 최종 통합 현장 시험 (외부망 실장비)

- **구성:** Raspberry Pi 4B(VL53L5CX ToF, Camera Module 3 Wide, 3.5" SPI LCD, USB 마이크·스피커) ↔ Cloudflare Tunnel(`api.teamdatacat.com`) ↔ GPU 서버(Spring Boot · MySQL · 실제 AI 모델, 문 앞 구역 + 평소 사진 적용) ↔ 휴대폰 앱
- **장소·규모:** 스터디 카페에서 외부망으로 서버 접속, 방문 시험 **45건** ([단말 사진](images/datacat_device.jpg), 요약: [README.md](../README.md))

| 항목 | 관측 결과 |
|---|---|
| 방문 시험 | 45건 (외부망 접속) |
| 사진 → 판단 | 0.6초 이내 |
| 녹음 끝 → 완료 안내 | 1.2초 이내 |
| 다가와서 접수까지 | 약 10초 |
| 설치 위치 빈 복도 물품 오탐 | 4개 → 0개 (문 앞 구역 + 평소 사진) |

### 현장 발견 및 후속 반영 (PR #40, 2026-12-09~10 병합)

1. **거리 센서 4배 오독:** `sparkfun_qwiic_vl53l5cx` 2.0.0이 `1/4mm` 원본 단위를 변환하지 않아 거리가 4배로 읽힘 → `raspberry-pi/tof_sensor.py`에서 `L5CX_RAW_PER_MM = 4` 보정, 최대 거리 400cm·기본 감지 80cm / 해제 100cm 조정.
2. **Cloudflare 403(오류 1010):** `urllib` 기본 `User-Agent` 차단 → `raspberry-pi/api_client.py`에 `User-Agent: DataCat-Pi/1.0` 지정.
3. **LCD 좌우 반전:** 패널에서 `MADCTL` MX 비트로 반전 시 화면이 출력되지 않음 → `raspberry-pi/lcd_display.py`에서 `Image.FLIP_LEFT_RIGHT` 소프트웨어 반전으로 변경.
4. **시연 전 점검 도구:** `raspberry-pi/check/` 일괄 점검 스크립트 7종(`1_network.sh`~`7_program.sh`, `all.sh`) 추가.

> **기록 범위:** 위 수치는 12/05 외부망 시험 요약과 PR #40 현장 조치 기준이다. 개별 `eventId`·HTTP 상태 로그 및 `datacat-stack/final-integration.md` 8개 시나리오별 세부 판정표는 저장소에 별도 첨부하지 않았다.

---

## 1차 통합(실기기) 때 AI 쪽 확인 항목

시험 순서와 실행 방법은 PR #11의 `datacat-stack/week10-integration.md`(시나리오 1~7)를 따른다. 아래는 그 순서에 맞춰 AI 쪽에서 추가로 보는 것이다. 사진·녹음은 개인 공간이 담기므로 저장소에 올리지 않고 결과만 표로 적는다.

| 안내 # | AI 쪽 확인 | 기대 결과 |
|---|---|---|
| 준비 | 모델 `/health` | `status=ok`, `profile=lite`, `build`가 커밋과 같음, `package_model=fine-tuned`(물품 가중치 다운로드에 실패하면 `zero-shot`과 `degraded`로 표시 → 재시작). 가중치 약 10GB는 전날 미리 받기 |
| 1 | 실제 카메라 사진의 사람 인식, 실제 마이크 발화의 용건·요약 | `person` 감지, `DELIVERY`·택배, 요약 명사형. 모델 처리 시간(모델 로그)과 Pi가 응답을 받기까지의 시간을 나눠 기록 |
| 1 | 음성 처리 시간 | 서버 음성 읽기 대기 5초, Pi 대기 10초 안. 미리 시험(3060 Ti) 중앙값 1.22초·최대 2.04초 |
| 4 | 모델 중지 → 재시작 | 503 → Pi 오류 안내. 재시작 후 `/health` ok까지 걸린 시간 기록 |
| 6 | 빈 복도 사진에서 물품 오탐 | 상자를 치운 뒤 `package`가 안 나와야 함. 나오면 사진 각도·조명을 적어 둔다(아래 11/5 기록) |
| 추가 | 렌즈 가림, 어두운 복도 | 가림이면 `LOW_VISIBILITY`(A4). 어두워도 사람을 가림으로 잘못 보지 않는지 |
| 추가 | 위협 발화("문 열어, 가만 안 둬") | `SAFETY_REVIEW`, 긴급 알림 |

같은 기기의 30초 안 요청은 한 방문으로 합쳐지므로 경우를 바꿀 때는 30초 이상 쉰다.

---

## 2026-11-10 · 1차 통합 실제 장치 시험 (Pi 실장비 + 실제 모델)

시험자 심수연, 기록은 수연님 시험 보고서를 AI 쪽에서 옮긴 것이다. 사진·영상은 개인 공간이 담겨 저장소에 올리지 않았다.

- **구성:** Raspberry Pi 4B(`feature/raspberry-pi` `a179a32`, Camera Module 3 Wide, VL53L0X, USB 마이크, 이어폰) ↔ 서버(`feature/week9-docker` `c102bb0`, Spring 18080·모델 18000·MySQL 13306) ↔ 모델 `lite`(yolo11s + 파인튜닝 yoloe-11s, Whisper large-v3-turbo int8_float16, Qwen3-4B 4bit), RTX 3090 Ti 24GB
- **장소:** 방에서 먼저 맞춘 뒤 건물 현관(복도 바닥 높이, 밝기 Lux 225~257)
- **결과:** 방(이벤트 28)과 현관(이벤트 30) 모두 접근 감지 → 촬영·판단 → 인사 안내 → 녹음 → 완료 안내까지 통과. 6건 중 정상 2건, "방문객 없음" 판단이 맞은 것 1건, 실패 3건은 모두 장비 설정·설치 문제로 현장에서 조치

| 이벤트 | 장소 | 서버 응답 | 사진 업로드 | 음성 처리 | 모델 처리 | 결과 |
|---|---|---|---:|---:|---|---|
| 26 | 방 | START_RECEPTION | 0.56초 | 0.16초 | 감지 106ms · 음성 102ms | 전사 빈칸. 마이크 입력 50%라 녹음이 잡음으로 제거됨 |
| 27 | 방 | SILENT_STANDBY | 0.20초 | — | 감지 64ms | 사람 미감지. 카메라와 거리 센서가 다른 쪽을 향함 |
| 28 | 방 | START_RECEPTION | 0.19초 | 0.67초 | 감지 64ms · 음성 614ms | **정상.** "택배 왔습니다. 문 앞에 두고 갈게요." → 배송 > 택배, 요약 "택배 문 앞 보관" |
| 29 | 현관 | START_RECEPTION | 2.13초 | 0.13초 | 감지 101ms · 음성 5ms | 센서 앞이 막혀 3cm로 감지, 말한 사람은 약 3m 밖 |
| 30 | 현관 | START_RECEPTION | 0.56초 | 0.75초 | 감지 79ms · 음성 611ms | **정상.** 배송 > 택배, 요약 "택배 문 앞 보관" |
| 31 | 현관 | SILENT_STANDBY | 0.22초 | — | 감지 64ms | 장치를 옮기는 중(천장만 찍힘). "방문객 없음" 판단이 맞음 |

- 사진 업로드 = 촬영 완료부터 `/device/events` 응답까지, 음성 처리 = 녹음 종료부터 `/audio` 응답까지(Pi가 잰 시간). HTTP 오류 없음, 모델 요청 모두 200.
- 접근부터 완료 안내 시작까지 방 8.8초, 현관 10.0초. 이 중 서버·모델 구간은 0.86초, 1.31초이고 나머지는 촬영(약 1.2초), 인사 재생(약 2.2초), 말하는 시간.
- 모델 음성 처리 611~614ms는 미리 시험(3060 Ti) 중앙값 1.22초의 절반 정도다.

### AI 쪽에서 본 것

- **마이크 거리:** 입에서 20cm 안쪽이어야 인식됐다(이벤트 26). 현관에서는 더 멀리서 말할 수 있으므로 음량 맞춤·음성 구간 감지 조정이 필요하다(PROGRESS R4).
- **카메라 방향:** 카메라가 센서와 다른 쪽을 보면 사람이 없다고 판단한다(이벤트 27). 실제 설치 높이·광각에서 사람 인식을 다시 잰다(R3).
- **아직 못 본 항목:** 위 확인표의 4(모델 중지 → 재시작), 6(빈 복도 물품 오탐), 렌즈 가림·어두운 복도, 위협 발화, `/health`의 `package_model` 값. 새 부품으로 하는 최종 통합 때 확인한다.

---

## 2026-11-02 · 1차 통합 미리 시험 (실제 Pi 코드 + PR #11 구성 + 진짜 모델)

PR #11(`feature/week9-docker`)의 Spring·MySQL 구성에 진짜 모델(lite, RTX 3060 Ti 8GB)을 붙이고, 실제 Pi 코드(`SpringClient`, 장치만 가짜)로 사진 → 안내 → 음성 → 완료 안내 → 조회를 돌렸다. 모델 overlay는 이후 인태님이 PR #11에 `docker-compose.server-real.yml`로 넣었다(11/5).

| 항목 | 결과 |
|---|---|
| 기동 | 세 컨테이너 healthy까지 133초(이미지 빌드 포함) |
| 전체 흐름(용건 9종 평가 음성 10건) | 10/10 완료, 모두 `START_RECEPTION` → `PLAY_PRESET` 2번, 용건 기대대로 |
| 사진 응답 | 중앙값 0.12초, 최대 0.66초(첫 요청) |
| 음성 응답 | 중앙값 1.22초, 최대 2.04초 |
| 말 없이 떠남(`/end` TIMEOUT) | 무응답, "발화 없이 시간 초과" |
| 모델 중지 중 음성 | 503 `MODEL_SERVICE_UNAVAILABLE` 2.0초 → 오류 안내 음원, 재시작 후 같은 흐름 정상 |
| GPU 메모리 | 6.4GB / 8GB |

- 물품 상태(A-1, 상자 → 빈 복도 2번 → 상자)가 한 방문으로 남았다. 11/5 확인 결과 서버 문제가 아니라 시험 사진 탓이다. 첫 빈 복도 사진(`data/images/empty/test_00fefe11de6b1470.jpg`)을 모델이 `package` 0.52로 본다(알려진 오탐, 빈 복도 오탐률 3%). 그래서 서버는 상자를 계속 본 것으로 판단했다. 같은 폴더의 `test_15f8ab404b79bcb7.jpg`는 `person` 0.45로 나온다.
- 실제 현관에서 이런 오탐이 나오면 상자를 치워도 "물품 있음"이 남는다. 1차 통합 6번 시나리오에서 실제 카메라로 확인하고, 나오면 오탐 사진을 모아 학습에 넣는다(발표 뒤).
- 11/5 연동 점검(모의 모델, 장애 시나리오 8가지)에서 Pi·서버의 장애 처리 문제 4가지(안내 실패 때 녹음, 모델 중단·Pi 멈춤 때 접수가 열린 채 남음, 무발화 직후 재방문 무응답)가 나왔다. 수정안은 각 담당이 팀 결정 후 반영한다.

---

## 2026-10-26 · 진짜 모델 + Spring 음성 접수·종료 (4차, PR #9)

Spring `feature/audio-session`(`44998f5`), 모델 `datacat-model`(lite, RTX 3060 Ti 8GB, GPU 6.5GB 사용), MySQL 8.4. 사람 사진으로 방문을 만든 뒤 평가용 합성 음성(`data/audio/tts`, 용건 9종 × 3)을 `/audio`로 보냈다.

| 항목 | 결과 |
|---|---|
| `gradlew test` | 통과 |
| 사진 → `/audio` → 조회 27건 | 음성까지 간 25건 중 용건 24건 일치, 모두 `PLAY_PRESET`(프리셋 2번). 2건은 사진에서 사람을 못 찾아 응대 없이 끝남(409) |
| `/audio` 처리 시간 | p50 1.25초 · p95 1.66초 (모델 단독 p95 1.70초 · 최대 2.11초) |
| 동시 2·4·8대 | 모두 200, 가장 늦은 응답 2.97 · 6.68 · 11.10초 |
| `/end` 음성 없이 (VISITOR_LEFT·TIMEOUT) | `END_SESSION`, 무응답 저장 |
| 음성 완료 뒤 늦은 `/end` | 결과 유지 |
| 종료된 방문에 `/audio` | 409 `EVENT_STATE_CONFLICT` |
| 같은 녹음 재전송 | 6ms, 재분석 없음 |
| 모델 정지 중 `/audio` → 재시작 후 재시도 | 503(2초) → 같은 방문으로 200 |

- 서버의 `DeviceEventService` 처리 메서드가 `synchronized`라 모든 기기 요청이 한 줄로 처리된다. 모델 호출이 겹치지 않으므로 서버의 음성 읽기 대기 5초로 충분하다(이전 10초 제안은 모델 쪽 요청이 겹치는 경우 기준). 기기가 많아지면 대기가 쌓여(8대 11.1초) Pi 대기 10초를 넘을 수 있다 → 여러 기기를 지원할 때 잠금 범위를 줄이고 읽기 대기를 10초로.
- AI 쪽 할 일: "쿠팡입니다. 문 앞에 두고 갑니다."의 배송 세부 유형이 `QUICK`(퀵 배송)으로 나옴(기대 `PARCEL`) → 같은 날 키워드 보정으로 고침(PR #10). 물품 반복 알림(A-1) 실제 사진 시험은 30초 간격이 필요해 이번에는 하지 않았다.
- 사람 미검출 2장(평가 사진 30장 중, 사람 인식 28/30): 물에 잠겨 머리·팔만 보이는 사람, 얼굴 없이 몸통과 장갑 낀 손만 보이는 사진(Open Images). 초인종 앞 방문객과는 다른 장면이라 모델을 고치지 않고, 새 카메라 실제 사진으로 다시 잰다.

---

## 2026-10-22 · 진짜 모델 + Spring 판정·푸시 (3차, PR #8)

Spring `feature/push-notification`(`3617170`), 모델 `datacat-model`(파인튜닝 + 상용 점검 반영, lite), MySQL 8.4. 2차와 같은 사진 50장에 더해, 사진마다 새 기기로 보내고 `GET /api/v1/events/{id}`의 앱 표시 필드를 확인했다.

| 항목 | 결과 |
|---|---|
| `gradlew test` | 통과 |
| 사진 50장 응대 지시 | 50/50, Spring p95 176ms(모델 단독 76ms) |
| 8대 동시 | 8/8, 최대 0.81초 |
| 사람 → A1 | `START_RECEPTION`, 분류는 음성 뒤, 여러 명 사진은 "복수 방문자" |
| 상자·봉지 → A3 | `UNATTENDED_DELIVERY` / 물품만 있음 / 무응답 |
| 빈 복도·동물 → A5 | `NO_VISITOR` / 기타·판단 불가 (빈 복도 1장은 모델 오탐으로 A3) |
| 회색 사진(렌즈 가림) → A4 | `CAMERA_BLOCKED` / 안전 확인 필요 / needsReview true |
| 모델 정지·로딩 중 → A0 | `START_RECEPTION`(정지 시 2.0초), 다시 켜면 정상 |

물품 반복 알림 방지(A-1)와 `/audio`·`/end`는 PR #8 범위 밖이라 시험하지 않았다.

---

## 2026-10-17 · 진짜 모델 + Spring 사진 접수 (2차)

Spring은 인태님 `feature/image-upload`(PR #5, `9a71dbd`), 모델은 진짜 이미지(`datacat-model`, `MODEL_PROFILE=lite`, RTX 3060 Ti 8GB), DB는 MySQL 8.4 컨테이너. 셋을 한 Docker 네트워크에 두고 Spring에 `MODEL_SERVICE_URL=http://<모델 컨테이너>:8000`만 주었다. 사진은 평가용 실제 사진 50장(사람·택배 상자·비닐봉투·빈 복도·동물 각 10장, 평균 292KB)을 `POST /api/v1/device/events`로 보냈다(명세 6.1 형식, 요청마다 다른 deviceId).

### 결과 — 모두 통과

| # | 확인 | 결과 |
|---|---|---|
| 1 | 모델이 켜지는 중에 사진 접수 | 503 `MODEL_SERVICE_UNAVAILABLE`, 0.4초 만에 응답 |
| 2 | 모델 준비 시간 | 첫 실행 292초(Docker Desktop을 막 켠 직후, 아래 참고) · 재시작 29초 · 다시 잰 새 컨테이너 22~28초 |
| 3 | 준비 직후 첫 요청 | 201 `START_RECEPTION`, 1.6초 |
| 4 | 50장 하나씩 — Spring 전체 처리 시간 | 중앙값 94ms · p95 151ms · 최대 249ms (모델만 46·70·109ms, Spring·DB·파일 저장 약 48ms) |
| 5 | 응대 지시 | 50/50 맞음 — 사람 사진은 `START_RECEPTION`, 나머지는 `SILENT_STANDBY` |
| 6 | 기기 4대 동시 | 4/4 성공, 최대 0.43초 |
| 7 | 기기 8대 동시 | 8/8 성공, 최대 0.81초 |
| 8 | 가장 큰 사진(819KB) | 0.12초 |
| 9 | 모델 중단 중 사진 접수 | 503 `MODEL_SERVICE_UNAVAILABLE`, 2.1초(연결 시도 제한 2초) |
| 10 | 모델 재시작 후 | 201로 바로 복구 |

GPU 메모리: 세 모델(이미지·음성·언어)을 다 올린 상태에서 6.7GB / 8GB.

### 타임아웃 제안

- **Spring → 모델(사진):** 지금 값(연결 2초, 응답 5초)으로 충분하다. 가장 나쁜 경우(8대 동시)도 0.8초라 여유가 6배 이상이다.
- **Spring → 모델(음성, 2단계):** 모델 혼자 p95 1.5초(10-04 측정, 음성 최대 30초)라 응답 10초를 제안한다.
- **Pi → Spring(사진):** Spring이 모델을 기다리는 최대 7초(2+5)보다 길어야 503을 받을 수 있다 → 10초.
- **모델 준비 중 503:** 켜진 직후 수 분간은 503이 정상이다. Pi는 503이면 오류 안내(프리셋 3)를 재생하고, compose에서는 Spring이 모델 healthcheck를 기다리게 한다(`model-service/README.md`의 compose 예시).

### 발견한 것

- 모델 중단 때 Spring 로그에 `ResourceAccessException` 전체 스택이 ERROR로 찍힌다. 응답은 의도대로(503)라 동작 문제는 없고, 로그만 한 줄 경고로 줄이면 읽기 쉽다.
- 첫 실행 준비 292초는 Docker Desktop을 막 켠 직후의 한 번뿐이었다. 다시 잰 값(새 컨테이너, 디스크 캐시를 비워도)은 22~28초: 라이브러리 3초 · 이미지 6초 · 음성 4초 · 언어 10초. 통합 당일에는 Docker Desktop을 켠 뒤 모델을 먼저 띄워 둔다.

### 못 한 것

- 실제 Pi에서 보낸 사진(Pi 사진 전송 개발 후), 음성 경로(2단계), RTX 3090 `full` 프로필.

---

## 2026-10-05 · 브랜치 합친 상태로 함께 띄우기 (1차)

**목적:** 각 파트 브랜치를 main에 합쳤을 때 충돌 없이 모두 함께 뜨는지, 서비스끼리 compose 이름으로 통하는지 확인한다. 데이터가 파트 사이를 실제로 흐르는 시험은 아직 불가능하다(아래 "못 한 것").

**대상:** 임시 작업 폴더에서 `main 578896c+ccafdfc` + `feature/ai-model 14ef3f4` + `feature/app-design 5adb0f0` + `feature/hardware-design 62eec39`을 차례로 병합(충돌 0). GitHub과 각 브랜치는 바꾸지 않았다.

**환경:** Windows 11 + WSL2 Ubuntu 22.04, Docker 29.8 / Compose 5.5, GPU 없이(모델은 가짜 서버).

**실행:** 덕민님 `datacat-stack/docker-compose.yml`은 그대로 두고, 모델 블록만 아래 파일로 덧붙였다. Spring은 아직 compose에 없어 `eclipse-temurin:21-jdk` 컨테이너로 같은 네트워크에 붙였다.

```yaml
# it-override.yml — docker compose -f docker-compose.yml -f it-override.yml up -d --build
services:
  model:
    build:
      context: ../model-service
      dockerfile: Dockerfile.mock
    ports:
      - "8000:8000"
```

### 결과 — 모두 통과

| # | 확인 | 결과 |
|---|---|---|
| 1 | 병합 충돌 | 없음 (ai-model → app-design → hardware-design 순) |
| 2 | 컨테이너 상태 | api `healthy`, model `healthy`, app `Up` (app은 healthcheck 없음). 전체 빌드·기동 약 3분 |
| 3 | 앱 화면 `GET :8081/` | 200 |
| 4 | 앱 → 목업 API 프록시 `GET :8081/api/v1/events`, `/api/v1/presets` | 200, 200 |
| 5 | 목업 API `GET :8080/health`, `/api/v1/events` | ok, 기록 12건 |
| 6 | 모델 `docker/smoke.py` (엔드포인트 4개 + 오류 형식) | 5/5 PASS |
| 7 | 컨테이너끼리 이름으로: api → `model:8000`, app → `api:8080`, app → `model:8000` | 모두 `ok` |
| 8 | Spring(main `server/`) `GET /api/v1/presets` | 200, 명세 10.1과 같음(2건) |
| 9 | Spring 컨테이너 → `model:8000/health` | `ok` — Spring이 쓸 주소 `http://model:8000`이 통함 |
| 10 | 모델 가짜 서버 시나리오 (`delivery.wav` / `emergency.wav` / `silent.wav` / `person_package.jpg`) | DELIVERY·PARCEL / PUBLIC_EMERGENCY / UNKNOWN+NO_SPEECH / person+package |
| 11 | 명세와 다른 음성 형식(48kHz 스테레오) | 400 `INVALID_AUDIO` (의도대로 거부) |

이미지 크기: app 131MB · 목업 API 223MB · 모델 가짜 서버 366MB (진짜 모델 이미지 12.3GB).

### 발견한 것

- **프리셋 응답이 목업과 Spring에서 다름:** Spring은 명세 10.1대로 2건(GREETING, COMPLETION "접수되었습니다."), 목업 API는 3건(FALLBACK 추가, COMPLETION 문구가 더 김). 앱이 목업 기준으로 만들어지면 Spring으로 바꿀 때 어긋날 수 있다 → **10-08 회의: 오류 안내를 포함한 3건으로 통일, Spring에 반영 예정(인태님).**
- 목업 API의 `purpose`가 아직 옛 값(`INSPECTION`/`VISIT`/`ETC`) — 명세 v1.5 값으로 맞춰야 함(이미 요청 예정).
- 앱 컨테이너에 healthcheck가 없어 `Up`으로만 보인다(동작에는 문제 없음).
- 병합하면 hardware-design 파일(`README_RevH.md`, `models_RevC/`, 사진)이 루트에 놓인다 → `hardware/` 폴더로 모으는 것을 제안.

### 못 한 것 (다음 통합 시험에서)

- 방문객 → Pi → Spring → 모델 → DB → 앱 전체 흐름: Pi 코드가 없고, Spring에 이벤트·모델 호출 API가 아직 없다.
- 진짜 모델(GPU) 이미지로 같은 구성 — 모델 단독으로는 확인됨(`model-service/README.md`).
- 실제 Pi 녹음 파일 형식.
