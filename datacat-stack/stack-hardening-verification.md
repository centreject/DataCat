# #28·#29 수정안 검증 기록

기준: main `0de79bf9f42dc131c5db9d5e4908de32e0c7233a`, 2026-11-27.

## 구현

- #28: `/api/v1/_mock` 관리 경로 전체를 기본 404로 닫는다. `MOCK_ADMIN_API_KEY` 설정 후 일치하는 `X-Api-Key` 헤더가 있는 요청만 허용한다. 잘못된 키는 401로 거절한다.
- #29: 실제 Spring 실행 기준은 `docker-compose.server.yml`로 정리한다. 웹 앱·기존 터널 설정을 덧붙이는 `docker-compose.server-app.yml`을 제공한다.
- 기존 `docker-compose.spring.yml`은 기존 프로젝트·볼륨 호환용으로 남기고 공용 Dockerfile·기본 dev 해제·HTTP healthcheck·시간대를 반영한다. FCM은 공용 FCM overlay로 명시적으로 켠다.
- 이전 root 소유 사진 볼륨의 쓰기 권한을 보존하기 위해 호환 구성의 root 실행은 유지한다. 새 기준 구성은 공용 Dockerfile의 일반 사용자를 사용한다. 기존 볼륨을 일반 사용자 소유로 이전하는 작업은 별도다.
- 오래된 clone·미구현 푸시 안내와 Pi 사진 시험 스크립트의 기본 포트를 수정한다.
- stack CI에서 관리 API 시험과 Compose 조합 검사를 실행한다.

## 이번 준비 환경에서 확인한 결과

| 검사 | 결과 | 범위 |
|---|---|---|
| Python 3.12.14, FastAPI 0.115.6, HTTPX 0.28.1 | 관리 API 테스트 11개 통과 | 닫힘·키 누락/오류·키 일치·부작용 차단·일반 API 유지 |
| 수정 전 main에 같은 테스트 적용 | 접근 차단 검사가 실패함을 확인 | 새 테스트가 기존 노출을 재현함 |
| Compose 2.40.3, PowerShell 7.4.6 | 구성 조합 7개 통과 | 실제 Compose config 사용, 임의 YAML 병합으로 대체하지 않음 |
| 환경변수 복원 검사 | 통과 | 시험 전 키·dev 설정을 시험 후 복원 |
| PowerShell 구문 검사 | 통과 | pi-sim.ps1 |
| actionlint 1.7.7 | 통과 | 새 stack.yml 문법, 외부 shellcheck/pyflakes 미사용 |

구성 검사에서는 임시 빈 env 파일과 가짜 키만 사용했다. 실제 Firebase 키·Cloudflare 토큰을 읽거나 FCM을 호출하지 않았다. Docker Engine 없이 독립 Compose 실행 파일로 config를 확인했다.

## 후속 확인

- Windows PowerShell 5.1에서 설정 검사와 Docker 테스트 이미지 빌드·실행 완료. 아래 후속 기록 참고.
- PR 생성 후 GitHub Actions의 새 stack 작업 성공 확인.
- 덕민님과 현재 터널 운영 구성을 확인하고 적용 시점·서버 연결 대상을 검토.
- 실제 이미지 빌드·웹 앱 화면·외부 터널 접속·휴대폰 푸시는 구성 검사와 별도로 확인.
- 실제 Pi·스피커·모델 통합 시험과 Pi PR #30 검토는 별도 진행.

위 결과는 로컬·모의 시험 범위다. 운영 서버 배포·실장비 통합 결과는 포함하지 않는다. GitHub CI 성공은 별도 실행 결과로 확인한다.

## Windows Docker 후속 검증 (2026-11-29)

- Windows PowerShell 5.1, Docker Engine 29.8.2에서 확인.
- 한글 사용자 경로에서 JSON 해석 오류가 발생해 Compose JSON을 파일에 저장하고 UTF-8로 읽도록 수정.
- 수정 후 Compose 설정 조합 7개 모두 PASS.
- python:3.12-slim 기반 관리 API 시험 이미지 빌드 성공.
- 네트워크 차단·읽기 전용 시험 컨테이너에서 관리 API 테스트 11개 모두 통과(0.164초).
- git diff --cached --check 통과.
- 실제 FCM 발송·운영 터널 접속·Pi·스피커·실제 모델 통합은 이번 시험에 포함하지 않음.
