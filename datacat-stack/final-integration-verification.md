# 최종 통합 설정 보완 검증 — 2026-12-01

## 기준과 변경

- 기준: `main`의 `e4c97ae55428b219080f76c9b56f192d3bde7213` (PR #38 병합 후).
- 실제 모델 Compose에 `DATACAT_MODEL_PACKAGE_ZONE` → `PACKAGE_ZONE` 전달 추가. 미설정·빈 값 기본 `[]`.
- 기존 Compose 검사 7개 유지, 실제 모델 관련 6개 추가. `stack` 워크플로는 같은 검사 스크립트를 실행한다.
- 모델 Dockerfile 변경 시에도 stack CI가 실행되도록 경로 조건 추가.
- 환경변수 예제, 최종 통합 준비 안내·시험표 추가.

## 준비 환경에서 실행한 검사

Linux, PowerShell 7.4.6, 공식 Docker Compose 2.40.3 실행 파일을 사용했다. Compose `config`는 Docker Engine 없이 실행했다.

| 검사 | 결과 |
| --- | --- |
| 기존 7개 + 실제 모델 조합·설정 전달 6개 | 13/13 PASS |
| 한글·공백이 있는 임시 경로에서 JSON 파일 읽기 | PASS |
| 호출한 PowerShell 프로세스의 기존 설정값 복원 | PASS |
| 구역 전달을 고정 `[]`로 바꾼 잘못된 구성 | 의도한 검사 실패 확인, 원본 복구 |
| GPU 예약 수를 바꾼 잘못된 구성 | 의도한 검사 실패 확인, 원본 복구 |
| `/models`를 읽기 전용으로 바꾼 잘못된 구성 | 의도한 검사 실패 확인, 원본 복구 |
| 모델의 기존 Settings로 `[]`·공백 포함 좌표 JSON 읽기 | PASS |
| stack YAML 읽기·실행 조건·검사 단계 확인 | PASS |
| PowerShell 검사 파일의 UTF-8 BOM 유지 | PASS |
| 패치 변경 내용 공백 검사 | PASS |

검사를 위해 사용한 가짜 키·좌표는 임시 파일이며 실제 설정에 적용하지 않았다.

## 별도 확인할 범위

- Windows PowerShell 5.1에서 패치 적용 및 13개 검사 실행 완료. 아래 후속 기록 참고.
- GitHub에 올린 커밋의 실제 stack CI 결과. 워크플로 파일 검사가 GitHub 실행 성공을 뜻하지 않는다.
- GPU 이미지 빌드·모델 로딩, 실제 설치 좌표·평소 사진 등록, Pi·스피커·마이크·휴대폰·터널 통합.
- 이번 변경은 Spring Java·관리 API·모델 판정 구현을 수정하지 않아 기존 Java·관리 API 테스트를 준비 환경에서 다시 실행하지 않았다.

실제 시험 결과는 [최종 통합 준비](final-integration.md)의 미실행 표와 구분해 추가한다.

## Windows 후속 검증 (2026-12-02)

- Windows PowerShell 5.1, Docker Compose v5.5.1에서 실행.
- origin/main e4c97ae 기준 fix/real-model-config 브랜치 생성.
- 7개 파일 패치 적용 및 변경 내용 공백 검사 통과.
- 기존 구성과 실제 모델 구성을 포함한 설정 검사 13개 모두 PASS.
- 검사 과정에서 컨테이너와 볼륨은 변경하지 않음.
- 실제 GPU 모델 실행·Pi·휴대폰·터널 통합은 이번 검사에 포함하지 않음.
- GitHub stack CI 결과는 PR 생성 후 별도로 확인.
