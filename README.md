# DataCat 무인현관

[![model-service](https://github.com/centreject/DataCat/actions/workflows/model-service.yml/badge.svg)](https://github.com/centreject/DataCat/actions/workflows/model-service.yml)
[![server](https://github.com/centreject/DataCat/actions/workflows/server.yml/badge.svg)](https://github.com/centreject/DataCat/actions/workflows/server.yml)
[![stack](https://github.com/centreject/DataCat/actions/workflows/stack.yml/badge.svg)](https://github.com/centreject/DataCat/actions/workflows/stack.yml)

사진과 음성으로 방문객을 파악해 앱으로 알려 주는 AI 초인종입니다.
2026-2학기 캡스톤디자인 프로젝트, 팀 DataCat.

<p>
  <img src="docs/images/datacat_device.jpg" alt="2026-12-05 현장 시험 때의 DataCat 단말" height="320">
  <img src="models_RevE3%28261129%29/images/hero.png" alt="3D 외함 Rev E.3 렌더" height="320">
</p>

- **발표 영상:** [YouTube](https://www.youtube.com/watch?v=TqgfmdFTh5k) (6분 36초, 팀원이 각자 맡은 부분을 직접 발표)
- **API 명세:** [API_v1_6.md](API_v1_6.md) (이전판 [API_v1_5.md](API_v1_5.md))
- **통합 시험 기록:** [docs/integration-test.md](docs/integration-test.md)
- **분류 판정표:** [판정표.md](판정표.md), [상황분류_종류와_조건.md](상황분류_종류와_조건.md)

## 어떻게 동작하나

집에 아무도 없을 때 방문객이 오면, 단말이 먼저 응대하고 결과를 집주인 앱으로 보냅니다.

```mermaid
flowchart LR
  Pi["Raspberry Pi 4 (ToF · 카메라 · 마이크 · LCD)"] -->|HTTPS / Tunnel| Spring["Spring Boot + MySQL"]
  Spring <-->|내부 API| Model["AI 모델 서비스 (YOLO · Whisper · Qwen3)"]
  Spring -->|FCM 푸시 · REST| App["Flutter 앱"]
```

1. **접근 감지:** 거리 센서(VL53L5CX)가 다가오는 사람을 감지합니다.
2. **사진 판정:** 사진을 찍어 서버로 보내면 AI가 사람·물품·동물을 찾습니다.
3. **안내·녹음:** 사람이 있으면 안내 음성을 내보내고 방문객의 말을 녹음합니다.
4. **용건 분류·요약:** 받아쓴 글에서 언어 모델이 용건 9가지, 긴급 여부, 20자 요약을 만듭니다. 용건이 애매하면 '확인 필요'로 표시해 집주인이 직접 보게 합니다.
5. **완료 안내·앱 알림:** 접수 완료를 안내하고 집주인 휴대폰에 알림을 보냅니다.

문은 열지 않고, 녹음 원본은 글자로 바꾼 직후 지웁니다.

## 구성

| 폴더 | 내용 | 담당 |
|---|---|---|
| [raspberry-pi/](raspberry-pi/) | 현관 단말: 접근 감지, 촬영, 안내 음성, 녹음, LCD 화면 | 심수연 |
| [server/](server/) | Spring Boot 서버: 방문 이벤트, 사진·음성 결과 묶기, FCM 알림 | 조인태 |
| [model-service/](model-service/) | AI 모델 서비스: YOLO11 + YOLOE, faster-whisper, Qwen3 (FastAPI, Docker) | 김민중 |
| [app/datacat_frontdoor/](app/datacat_frontdoor/) | Flutter 앱: 방문 기록, 상세, 알림 정책 | 김덕민 |
| [datacat-stack/](datacat-stack/) | Docker 실행 묶음: 목업 API, 실제 서버 구성, Compose CI | 김덕민, 조인태 |
| [models_RevE3(261129)/](models_RevE3%28261129%29/README_RevE3.md) 외 | 3D 외함 모델 (CadQuery, STL·STEP) | 김덕민 |

### 빠른 실행

```bash
cd datacat-stack
docker compose up -d --build                                     # 웹 앱 + 목업 API (데모)
docker compose -f docker-compose.server.yml up -d --build --wait # Spring + MySQL + 목업 모델
```

GPU 실제 모델·Pi·FCM·터널 실행 방법은 각 폴더의 README에 있습니다.

## 결과

### 현장 통합 시험 (2026-12-05, 스터디 카페 외부망)

| 항목 | 값 |
|---|---|
| 방문 시험 | 45건 (외부망으로 서버 접속) |
| 확인한 상황 | 택배 접수, 안내 전 이탈, 카메라 가림, 여러 명 방문, 장치 오류 종료 |

### 실장비 응답 시간 (2026-11-10 ~ 11-29, 정상 접수 4건 기준)

| 항목 | 값 |
|---|---|
| 사진 → 판단 | 0.6초 이내 |
| 녹음 끝 → 완료 안내 | 1.2초 이내 |
| 다가와서 접수까지 | 약 10초 |

시험일별 값은 [통합 시험 기록](docs/integration-test.md)에 있습니다.

### 모델 평가 · 자동 테스트

| 항목 | 값 | 기준 |
|---|---|---|
| 처음 보는 문장 45개 용건 분류 | 96% (긴급·위협 90%) | 2026-11-17 (`deokmin_cases.jsonl`) |
| 물품 인식 (공개 사진) | 상자 98%, 봉지 100% | 2026-10-17 (Open Images) |
| 설치 위치 빈 복도의 물품 오탐 | 4개 → 0개 (문 앞 구역 + 평소 사진) | 2026-11-29 (초인종 높이 사진) |
| 자동 테스트 (CI) | AI 단위 299개(GPU 39개 별도) · 서버 155개 · 스택 24개(Compose 13 + 목업 API 11) | `main` CI 기준 (서버 수는 11/8 기준; Pi 7·앱 3 테스트 파일 별도) |

## 한계

- 주변 대화가 섞이거나 멀리서 말하면 인식이 떨어집니다.
- 거리 센서는 설치 환경마다 감지 거리를 다시 맞춰야 합니다.
- 실제 현관에서 오래 시험하지 못했습니다.
- 외부에 공개해 운영하려면 이벤트·사진·단말 API 전반에 인증을 더해야 합니다.

## 팀

| 이름 | 역할 |
|---|---|
| 김민중 | 팀장, AI 모델 |
| 조인태 | Spring 서버, 서버 통합 구성 |
| 심수연 | 라즈베리파이 단말, 시스템 통합 |
| 김덕민 | 앱, 시험 환경, 분류 판정표, 3D 외함 |
