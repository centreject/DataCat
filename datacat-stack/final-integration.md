# 최종 통합 준비 — 2026년 12월 5일

서버 담당 조인태. 이 문서는 준비 절차와 미실행 시험표다. 실제 장비 결과는 시험 후 작성한다.

> **2026-12-05 현장 시험 연계:** 스터디 카페 외부망 실기 시험(45건) 요약 수치와 현장 수정 내역(PR #40)은 [docs/integration-test.md](../docs/integration-test.md) 및 루트 [README.md](../README.md)에 기록했다. 아래 4장의 8개 시나리오별 세부 증거(`eventId`·HTTP 상태 등)는 개별 기록이 추가되기 전까지 미실행 표기를 유지한다.

## 1. 이번 변경

- 실제 모델용 `docker-compose.server-real.yml`에 문 앞 구역 설정 전달을 추가했다.
- `.env`의 `DATACAT_MODEL_PACKAGE_ZONE` → 모델 컨테이너의 `PACKAGE_ZONE`으로 전달한다.
- 생략하거나 빈 값이면 `[]`가 되어 구역 필터는 꺼진다. 이미 등록된 평소 사진 정보는 지우지 않는다.
- 실제 모델 4개 조합, 사용자 설정 전달, 빈 값 기본값 검사를 추가해 Compose 검사 사례는 7개에서 13개가 됐다.
- Spring API, 모델의 판정 코드, Pi 코드는 이번 변경 대상이 아니다. Spring이 평소 사진 등록 API를 자동 호출하지 않는다.

## 2. GPU 없이 먼저 검사

PowerShell에서 다음 명령을 실행한다. 실제 `.env`와 키 파일을 읽지 않고 임시 예제 설정을 사용한다. 컨테이너·볼륨을 만들거나 중단하지 않는다.

```powershell
cd C:\springproject\DataCat
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\datacat-stack\check-stack-config.ps1
```

`PASS 1/13`부터 `PASS 13/13`, 마지막 `All Compose configuration checks passed`를 확인한다. GitHub의 `stack` CI도 같은 스크립트를 실행한다.

| 추가 사례 | 확인 내용 |
| --- | --- |
| 8 | 실제 모델 Dockerfile·lite 기본값·GPU 예약·쓰기 가능한 `/models` 볼륨·Spring 모델 준비 대기 |
| 9 | 실제 모델 + FCM 키 읽기 전용 연결 |
| 10 | 실제 모델 + 웹 앱 + 터널 |
| 11 | 실제 모델 + 웹 앱 + 터널 + FCM |
| 12 | 임시 `.env`의 공백 포함 구역 JSON·full 프로필·빌드 커밋 전달, 명시한 프로젝트의 볼륨 이름 |
| 13 | 빈 구역·프로필·빌드 값의 기본값 복귀 |

설정 검사 PASS는 GPU 실행, 실제 모델 인식, 외부 터널 접속, 휴대폰 수신 성공을 뜻하지 않는다.

## 3. GPU PC 담당자와 실행 설정 확정

모이기 전에 아래 정보를 한 번 맞춘다. 기존 `.env`를 예제로 덮어쓰거나 기존 프로젝트 이름을 임의로 바꾸지 않는다. 프로젝트 이름이 바뀌면 DB·사진·가중치 볼륨도 달라진다.

| 항목 | 확정할 값 |
| --- | --- |
| 코드 | 서버·Pi·앱의 커밋, 모델 `/health`의 build |
| 실행 위치 | Spring·MySQL·실제 모델을 실행할 GPU PC |
| 기존 구성 | 사용 중인 Compose 프로젝트 이름, `-f` 파일 조합, 포트 |
| 접속 | Pi와 앱이 사용할 동일한 Spring 주소. 터널 사용 시 기존 목업이 아닌 Spring으로 연결되는지 확인 |
| 푸시 | 해당 GPU PC의 Firebase 키 경로, FCM overlay, 앱 토큰 등록 |
| 문 앞 구역 | 카메라 각도 확정 후 모델·Pi 담당자가 정할 좌표 |

`datacat-stack/.env`에는 필요한 항목만 추가한다. 좌표가 확정되기 전에는 다음 값으로 둔다.

```dotenv
DATACAT_MODEL_PROFILE=lite
DATACAT_MODEL_PACKAGE_ZONE=[]
```

좌표는 0~1 범위의 `[x,y]` 세 점 이상으로 이루어진 JSON 배열이다. 다음은 형식 예제이며 설치 좌표가 아니다.

```dotenv
DATACAT_MODEL_PACKAGE_ZONE='[[0.1,0.8],[0.5,0.8],[0.5,1.0],[0.1,1.0]]'
```

PowerShell 환경변수에 같은 이름이 남아 있으면 `.env`보다 우선한다. 실제 적용 값은 아래 baseline 조회의 `zone`으로 확인한다. 설정을 바꾸고 단순 `restart`만 하면 새 환경변수가 적용되지 않으므로 동일한 Compose 조합의 `up`으로 반영한다.

GPU PC의 실제 실행 명령은 [기존 실장비 통합 안내](week10-integration.md)를 따른다. 사용 중인 프로젝트 이름과 FCM·앱·터널 조합을 유지하고, 모델 이미지 빌드 전에 `DATACAT_MODEL_BUILD_COMMIT`을 현재 커밋으로 지정한다. 모델 이미지와 가중치는 전날 준비한다.

기준 구성의 기본 포트를 쓰는 GPU PC에서 다음 조회를 수행한다. 포트를 바꿨으면 실제 값으로 바꾼다.

```powershell
Invoke-RestMethod 'http://localhost:18080/api/v1/presets'
Invoke-RestMethod 'http://localhost:18000/health'
Invoke-RestMethod 'http://localhost:18000/internal/v1/vision/baseline'
```

- 프리셋: 인사·완료·오류 안내 3개.
- 모델: `status=ok`, 합의한 `profile`, 현재 이미지의 `build`, `package_model=fine-tuned` 확인. `degraded`면 실패 항목을 모델 담당과 확인한다.
- baseline: 실제 `zone`과 `photos` 수 확인. `photos=0`이면 등록된 평소 사진이 없는 상태다. 사진 등록은 카메라 설치 후 모델 담당과 진행한다.
- 모델 키를 별도로 켠 환경이면 내부 API 조회에도 `X-Api-Key`가 필요하다. 키는 로컬에서만 사용한다.
- `/models` 볼륨에 가중치와 `package_baseline.json`이 함께 보존된다. 구역 변경은 평소 사진 정보를 자동 삭제하지 않는다.
- 앱 데모 모드를 끄고 실제 Spring 주소에 토큰을 등록한다. 목업의 ‘테스트 방문 만들기’ 버튼은 실제 Pi 통합 시험을 대신하지 않는다.

## 4. 토요일 실제 시험표

정상 안내 뒤 녹음·배송 접수와 무발화는 [11/29 Pi 시험](https://github.com/centreject/DataCat/pull/35)에 서버 연동 결과가 있다. 장치 오류의 서버 연동과 Pi의 409 처리는 [PR #30 댓글](https://github.com/centreject/DataCat/pull/30#issuecomment-7253709090)에 미검증으로 남아 있다. 아래는 최신 최종 구성으로 확인할 항목이다.

독립 사례 사이에는 30초 넘게 쉬고 Pi가 감시 상태로 돌아왔는지 확인한다. 같은 기기 요청이 30초 안에 같은 방문으로 묶일 수 있다.

| 번호 | 재현 | 서버 담당 확인 | Pi·앱 확인 | 결과 |
| --- | --- | --- | --- | --- |
| 1 | 접근 후 ‘택배 왔습니다’ 발화 | 같은 eventId로 사진·음성·배송 결과 저장 | 안내가 끝난 뒤 녹음, 완료 안내, 푸시와 상세·사진 일치 | 미실행 |
| 2 | 안내 전 이탈 / 안내 후 무발화 | VISITOR_LEFT와 TIMEOUT 구분, 종료 시각 저장 | 감시 복귀, 앱 표시가 실제 상황과 일치 | 미실행 |
| 3 | 수연님이 안내 출력 또는 마이크 오류 재현 | DEVICE_CANCELLED 수신·종료, ‘단말 확인 필요’ 저장 | 안내 실패 시 녹음 안 함, 오류 화면과 앱 표시 | 미실행 |
| 4 | 사진 접수 후 후속 요청 없이 Pi 응대 중단 | 대기 방문 자동 종료. 기본 120초 + 5초 주기 점검, 부하에 따른 지연 기록 | 앱 상세가 해당 방문 오류 종료로 표시 | 미실행 |
| 5 | TIMEOUT·DEVICE_CANCELLED·자동 만료로 종료된 방문에 늦은 음성 요청 | 409 EVENT_STATE_CONFLICT, 기존 종료 결과 유지 | Pi에서 409를 받은 뒤 재전송·완료 안내 없이 정리 | 미실행 |
| 6 | 사진 접수 후 모델 중단, 음성 요청, 모델 복구 | 503 등 실제 상태와 시간 기록, 복구 후 새 방문 정상 | 오류 안내·감시 복귀, 새 방문 접수 가능 | 미실행 |
| 7 | 빈 현관 → 문 앞 택배 → 치움 → 새 택배 | 구역·평소 사진 설정 기록, 물품 상태 전환·반복 알림 확인 | 실제 설치 화면으로 오탐·미탐 관찰 | 미실행 |
| 8 | 정상 기록 후 같은 프로젝트의 서버 재시작 | 같은 방문·사진 재조회, DB·사진 유지 | 기존 알림에서 같은 상세 조회 | 미실행 |

5번은 수연님과 Pi 쪽 시험 입력을 맞춰 진행한다. 서버에 직접 HTTP 요청만 보냈다면 서버 시험으로 기록하며, Pi 처리까지 검증했다고 적지 않는다. 정상 음성 처리가 완료된 방문에 동일 음성을 재전송하는 경우는 기존 응답을 유지할 수 있으므로 409 재현용으로 쓰지 않는다.

안내 재생 프로그램이 성공했지만 물리적 스피커에서 소리가 안 나는 경우는 실제 청취로 확인한다. 음성 읽기 대기 기본 5초는 유지하고, 모델 처리 시간·Pi의 HTTP 왕복·전체 응대 시간을 나눠 기록한 뒤 조정 여부를 판단한다.

## 5. 남길 증거

각 사례에 날짜·커밋·모델 profile/build·eventId·HTTP 상태·action·처리 시간·서버 조회 결과·휴대폰 수신·실제 음원 확인을 적는다. 미실행은 미실행으로 남긴다. 사진·전사문·키·전체 DB 덤프는 공개 저장소에 넣지 않는다.

`smoke_server.py`와 `check_session_safety.py`는 기존 모의 모델 시험용이다. 그 PASS를 실제 모델이나 장비 검증 결과로 바꾸어 기록하지 않는다.
