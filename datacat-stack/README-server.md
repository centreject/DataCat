# 서버 Docker 통합 시험

서버 실행 기준 구성: `docker-compose.server.yml`. 실행 안내 정리: 2026-11-27.

실제 모델과 Pi를 연결하는 절차는 [10주차 실장비 통합 시험](week10-integration.md)을 따른다.

최종 통합 전 설정과 남은 실장비 시험은 [최종 통합 준비](final-integration.md)를 참고한다. `check-stack-config.ps1`은 실제 모델 조합을 포함해 13개 설정 사례를 검사하며, GPU나 서비스 기동 없이 실행한다.

## 구성과 출처

이 파일은 Spring·MySQL·모의 모델을 실행하는 기준 구성이다. 현재 main에 서버·모델·Flutter 앱 코드가 모두 있다. 서버만 시험할 때는 `docker-compose.server.yml` 하나를 사용한다. 웹 앱도 필요하면 `docker-compose.server-app.yml`을 추가한다. 목업용 기본 파일 `docker-compose.yml`이나 기존 호환용 `docker-compose.spring.yml`을 이 기준 구성과 합치지 않는다.

| 서비스 | 호스트에서 접근 | 컨테이너 간 주소 | 저장 |
|---|---|---|---|
| Spring | http://localhost:18080 | http://api:8080 | spring-snapshots Volume |
| MySQL 8.4 | 127.0.0.1:13306 | db:3306 | db-data Volume |
| 모의 모델 | http://localhost:18000 | http://model:8000 | 시험용, 모델 가중치 불필요 |

Compose 프로젝트 이름은 datacat-week9다. 기존 단독 datacat-model-mock과 httpd 컨테이너를 사용하거나 삭제하지 않는다. 로컬 MySQL과 별도 DB여서 기존 방문 21·22번 등이 새 목록에 나타나지 않는 것이 정상이다. 기존 DB 기록을 지우거나 이동하지 않는다.

## 1. 실행

Docker Desktop이 준비된 뒤 PowerShell에서 한 줄씩 실행한다. 기존 IntelliJ 서버와 로컬 MySQL은 이 구성의 실행에 필요하지 않다.

```powershell
cd C:\springproject\DataCat\datacat-stack
docker compose -f docker-compose.server.yml config --quiet
docker compose -f docker-compose.server.yml up -d --build --wait --wait-timeout 300
docker compose -f docker-compose.server.yml ps
curl.exe -i "http://localhost:18080/api/v1/presets"
curl.exe -i "http://localhost:18000/health"
```

최초 실행에는 Java·Python·MySQL 이미지와 Gradle·Python 의존성 다운로드가 필요하다. 빌드 중 로그가 길어도 최종 성공/오류를 확인한다. `api`, `db`, `model`이 모두 healthy이고, 프리셋 HTTP 200과 모델 health의 profile=mock이면 준비 완료다.

서버 Dockerfile은 Java 21로 bootJar를 만든다. 테스트는 이미지에 포함하지 않으며, 빌드에서는 기존 자동 테스트를 다시 돌리지 않는다. 실제 컨테이너 검증은 아래 절차로 한다. DB는 실제 DB 사용자로 SELECT 1이 성공해야 healthy, Spring은 방문 조회 API가 성공해야 healthy다.

## 2. 사진·음성·종료 API 시험

아래 스크립트는 모델 컨테이너에 이미 있는 Python·Pillow를 사용한다. PC에 Python을 설치하지 않아도 된다. 합성 JPEG·무음 WAV를 전송하고 파일 이름으로 정해진 모의 결과를 받는다. 실제 인식 정확도 시험은 아니다. 시험 실행마다 방문 2개가 새로 생성된다.

```powershell
$smokeResult = docker compose -f docker-compose.server.yml exec -T model python /opt/datacat-tests/smoke_server.py run
if ($LASTEXITCODE -ne 0) { throw "통합 시험이 실패했습니다. 표시된 FAIL 내용을 확인해 주세요." }
$smokeResult

$dockerEvidenceDir = "C:\springproject\datacat-test-files"
[System.IO.Directory]::CreateDirectory($dockerEvidenceDir) | Out-Null
$dockerEvidencePath = Join-Path $dockerEvidenceDir "week9-docker-smoke.json"
[System.IO.File]::WriteAllText($dockerEvidencePath, ($smokeResult -join "`n"), [System.Text.UTF8Encoding]::new($false))
```

정상 결과는 JSON의 `result: PASS`다. 프리셋 조회, 사진 접수 201, 동일 방문 음성 접수 200·PLAY_PRESET·2번, 배송 상세·전사문·사진 조회, 같은 녹음 재전송의 응답 유지, 별도 방문의 /end를 확인한다. 이 스크립트는 푸시 수신·실제 음원 재생·재분석 횟수까지 입증하지 않는다.

## 3. 컨테이너 재생성 뒤 기록·사진 유지

2번의 PASS 기록 파일을 저장한 후 진행한다. 아래 `down`에는 Volume 삭제 옵션을 붙이지 않는다.

```powershell
docker compose -f docker-compose.server.yml down
docker compose -f docker-compose.server.yml up -d --wait --wait-timeout 300
Get-Content -LiteralPath "C:\springproject\datacat-test-files\week9-docker-smoke.json" -Raw | docker compose -f docker-compose.server.yml exec -T model python /opt/datacat-tests/smoke_server.py verify
```

`result: PASS`, `check: database-and-snapshot-persistence`면 저장했던 방문 번호·배송 결과·종료 기록·사진 SHA-256이 유지된 것이다. 2번 run을 다시 실행하는 것은 새 방문 생성이므로 기존 기록 유지 검증을 대신하지 않는다.

## 4. 종료·다음 실행·문제 확인

```powershell
# 컨테이너만 중지
docker compose -f docker-compose.server.yml stop
# 다음 실행
docker compose -f docker-compose.server.yml up -d --wait --wait-timeout 300
# 문제 확인
docker compose -f docker-compose.server.yml logs --tail 80 api db model
```

로그를 공유할 때 개인 사진·전사문·비밀번호·서비스 계정 파일을 붙이지 않는다. 포트 충돌이면 `server.env.example`의 필요한 DATACAT_TEST_*_PORT 항목만 기존 `.env`에 반영하고 접속 URL도 맞춘다. 기존 `.env`를 예제 파일로 덮어쓰지 않는다. DB 비밀번호 변경은 기존 Volume의 DB 사용자 비밀번호를 자동 변경하지 않는다. 처음 만든 DB 비밀번호를 유지하거나 DB 사용자 설정을 함께 변경한다.

## 5. Android 푸시 후속 시험

기본 구성은 FCM_ENABLED=false다. 컨테이너 통합·영속성 확인 후 기존 Firebase 서비스 계정 파일을 읽기 전용으로 연결한다.

```powershell
$env:DATACAT_TEST_FCM_KEY_FILE = "C:/springproject/datacat-secrets/firebase-service-account.json"
Test-Path $env:DATACAT_TEST_FCM_KEY_FILE
docker compose -f docker-compose.server.yml -f docker-compose.server-fcm.yml config --quiet
docker compose -f docker-compose.server.yml -f docker-compose.server-fcm.yml up -d --wait --wait-timeout 300
```

Test-Path가 True일 때만 진행한다. 앱의 서버 주소를 `http://PC의IPv4주소:18080`으로 바꾸고 데모 모드를 끈 뒤 새 서버에 푸시 토큰을 재등록한다. 새 DB에는 기존 IntelliJ 서버에 등록했던 토큰이 없으므로 재등록이 필요하다. PC와 휴대폰의 네트워크 연결도 확인한다.

FCM을 켠 상태의 이후 up/stop 명령에는 두 -f 파일을 함께 사용한다. 기본 파일만으로 다시 up하면 FCM이 꺼진 구성으로 돌아간다. 실제 수신·같은 방문 알림 갱신·상세 일치·중복 알림 여부는 휴대폰에서 관찰한다.

## 6. 웹 앱·터널 추가

```powershell
docker compose -f docker-compose.server.yml -f docker-compose.server-app.yml up -d --build --wait --wait-timeout 300
```

웹 앱은 기본 8081 포트에서 같은 프로젝트의 Spring으로 요청한다. 푸시도 켜려면 FCM 키 환경변수를 유지하고 위 명령에 `-f docker-compose.server-fcm.yml`을 추가한다. 터널은 담당자와 연결 대상을 확인한 뒤 `--profile tunnel`을 추가한다. 실제 Cloudflare 호스트명 설정·기존 서비스 전환은 별도 작업이다.

기존 `datacat` 프로젝트를 사용 중이면 [기존 구성 호환 안내](README.md#기존-spring-구성-호환)를 먼저 확인한다. `datacat-week9`로 실행한다고 기존 `datacat`의 DB·토큰이 이동하지 않는다.

## 검증 범위

- 기존 Docker 사진·음성·종료 API 시험과 재생성 후 기록·사진 유지 결과는 9주차 실행 기록에 해당한다.
- 세션 오류 종료·자동 만료와 Windows/휴대폰 후속 검증 기록은 [11주차 검증 기록](../server/docs/week11-verification.md)을 따른다.
- 새 구성 변경의 검증 범위는 `check-stack-config.ps1`과 PR 검증 결과를 확인한다. Compose config 성공은 실제 이미지 빌드·앱 화면·터널 접속 성공을 뜻하지 않는다.
- 기본 구성은 모의 모델을 사용한다. 실제 Pi·스피커·모델 통합은 별도로 수행한다.

참고: https://docs.docker.com/compose/how-tos/startup-order/ · https://docs.docker.com/compose/how-tos/project-name/ · https://docs.docker.com/compose/how-tos/multiple-compose-files/extends/
