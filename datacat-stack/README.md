# DataCat Docker 실행 안내

실제 서버 시험은 **`docker-compose.server.yml`**을 기준으로 한다. 기본 파일 `docker-compose.yml`은 웹 앱과 목업 API 시연용이다. 두 기본 파일을 서로 합치지 않는다.

## 실행 구성 선택

| 목적 | 사용하는 파일 | 기본 API 포트 | Compose 프로젝트 |
|---|---|---|---|
| 실제 Spring·MySQL·모의 모델 | `docker-compose.server.yml` | 18080 | `datacat-week9` |
| 위 구성에 웹 앱 추가 | 위 파일 + `docker-compose.server-app.yml` | 18080, 웹 8081 | `datacat-week9` |
| 위 구성에 휴대폰 푸시 추가 | 위 파일들 + `docker-compose.server-fcm.yml` | 동일 | 동일 |
| 목업 API·웹 앱 시연 | `docker-compose.yml` | 8080, 웹 8081 | `datacat` |
| 기존 Spring 실행 환경 유지 | `docker-compose.yml` + `docker-compose.spring.yml`, `--profile backend` | 8080 | `datacat` |

실제 모델을 쓰는 경우는 [10주차 통합 시험](week10-integration.md)의 별도 모델 overlay를 사용한다. 모의 모델 시험으로 실제 추론·장비 검증을 대신하지 않는다.

Docker Desktop 또는 Docker Engine과 Compose가 필요하다. 명령은 `datacat-stack`에서 실행한다. 기존 `.env`가 있으면 필요한 항목만 추가하고, 예제 파일로 덮어쓰지 않는다.

## 실제 서버와 웹 앱

서버만 실행·시험하는 상세 순서는 [README-server.md](README-server.md)에 있다. 웹 앱도 함께 실행하려면:

```powershell
docker compose -f docker-compose.server.yml -f docker-compose.server-app.yml config --quiet
docker compose -f docker-compose.server.yml -f docker-compose.server-app.yml up -d --build --wait --wait-timeout 300
```

앱은 `http://localhost:8081`, API는 `http://localhost:18080/api/v1/events`다. 웹 nginx는 같은 Compose의 `api:8080`으로 전달한다. 휴대폰 앱은 서버 PC의 IPv4 주소와 18080 포트를 사용한다. 포트를 바꾸면 `DATACAT_TEST_API_PORT`도 맞춘다.

`server/`, `model-service/`, `app/`은 현재 main에 있으므로 삭제된 옛 브랜치를 따로 clone할 필요가 없다. Pi 없이 합성 사진 요청을 보내려면 Windows에서 `.\pi-sim.ps1`을 사용한다. 기본 주소는 `http://localhost:18080`, 기존 Spring 환경은 `.\pi-sim.ps1 -Api http://localhost:8080`처럼 지정한다.

외부 접속은 기존 터널 담당자와 연결 대상을 확인한 뒤 `--profile tunnel`을 추가한다. `CF_TUNNEL_TOKEN`은 로컬 `.env` 또는 환경변수에만 둔다. 새 overlay는 기존 `app`·`tunnel` 설정을 재사용하며, Cloudflare의 실제 호스트명·ingress 설정을 바꾸지 않는다. 내부 연결 대상이 `app:80` 또는 `api:8080`인지 확인한다.

## 목업 시연과 시험용 API 보호

```powershell
docker compose -f docker-compose.yml up -d --build
```

목업은 예시 방문을 돌려주며, 기본 180초마다 시연용 새 방문을 만든다. `MOCK_AUTO_VISIT_SECONDS=0`으로 자동 생성을 끌 수 있다. 사람 방문의 응대 중 표시 시간은 `MOCK_RECEPTION_SECONDS` 기본 20초다.

`/api/v1/_mock/*`는 방문 강제 생성·푸시 시험·발송 상태 조회를 위한 **관리용** 경로다. 외부 터널뿐 아니라 API 직접 포트에도 같은 보호를 적용한다.

| 설정 / 요청 | 결과 |
|---|---|
| `MOCK_ADMIN_API_KEY` 비어 있음 | 404, 관리 API 닫힘 |
| 키 설정, `X-Api-Key` 누락 또는 불일치 | 401, 실행 차단 |
| 키 설정, 헤더 일치 | 기존 관리 기능 실행 |

관리 시험이 필요할 때만 같은 PowerShell 창에서 임시 키를 만든다. 아래 명령은 목업 API 컨테이너를 갱신하므로 운영 중인 시연 환경에서는 담당자와 적용 시점을 맞춘다.

```powershell
$mockBytes = New-Object byte[] 32
$mockRng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$mockRng.GetBytes($mockBytes)
$mockRng.Dispose()
$env:MOCK_ADMIN_API_KEY = [BitConverter]::ToString($mockBytes).Replace('-', '')
docker compose -f docker-compose.yml up -d --build api
$mockHeaders = @{ 'X-Api-Key' = $env:MOCK_ADMIN_API_KEY }
Invoke-RestMethod -Uri 'http://localhost:8080/api/v1/_mock/push' -Headers $mockHeaders
Invoke-RestMethod -Method Post -Uri 'http://localhost:8080/api/v1/_mock/visits' -Headers $mockHeaders
```

포트 변경 시 위 주소도 맞춘다. 키는 URL 쿼리·앱 소스·APK·스크린샷·GitHub에 넣지 않는다. 앱의 목업 시험 버튼은 관리 키를 보내지 않으므로 차단된다. 관리 시험은 위 PowerShell 요청으로 한다. 일반 방문 조회·프리셋 조회·휴대폰 토큰 등록은 기존대로 동작한다. 이 변경은 전체 서비스 로그인/사용자 인증을 구현한 것은 아니다.

## 기존 Spring 구성 호환

기존 `datacat` 환경을 사용 중이면 당장 새 프로젝트로 옮기지 않아도 된다.

```powershell
docker compose -f docker-compose.yml -f docker-compose.spring.yml --profile backend up -d --build --wait --wait-timeout 300
```

기존 파일도 공용 `server/Dockerfile`을 사용하고, 기본 dev 프로필을 끄며, 실제 방문 조회 HTTP 응답으로 상태를 확인한다. 푸시는 기본 꺼짐이며 [PUSH.md](PUSH.md)의 FCM overlay를 함께 써야 켜진다. `.env`의 `SPRING_PROFILES=dev`를 유지하면 과거 예시 기록이 계속 들어갈 수 있으니 의도한 경우에만 설정한다. 이미 DB에 들어간 기록은 이 변경으로 삭제되지 않는다.

기존 사진 볼륨은 이전 root 실행으로 생성됐을 수 있어 호환 구성은 root 실행을 유지한다. 새 기준 구성은 공용 Dockerfile의 일반 사용자로 실행한다. 기존 환경도 일반 사용자로 바꾸려면 먼저 사진 볼륨의 소유권과 쓰기 권한을 별도로 이전해야 한다.

`datacat`과 `datacat-week9`는 서로 다른 DB·사진 볼륨을 사용한다. 프로젝트 이름을 바꾸면 기존 기록이 자동으로 옮겨지지 않는다. 이 정리는 기존 볼륨을 삭제하거나 데이터 이전을 수행하지 않는다. 두 웹 앱을 동시에 띄우면 8081 포트가 겹치므로 실제 전환은 담당자 검토 후 진행한다.

## 변경 검증

```powershell
& .\check-stack-config.ps1
docker build -f mock-api/Dockerfile.test -t datacat-mock-admin-tests mock-api
docker run --rm --network none --read-only --tmpfs /tmp datacat-mock-admin-tests
```

첫 명령은 임시 가짜 키와 빈 환경 파일로 7가지 Compose 조합을 검사한다. 기존 `.env`·Firebase 키를 읽지 않으며 컨테이너·볼륨도 변경하지 않는다. 테스트 이미지의 11개 시험은 실제 FCM 대신 모의 발송기를 사용한다. 같은 검사를 `.github/workflows/stack.yml`에서 PR·main 변경 시 실행한다. Spring의 Java 테스트 CI는 기존 `server.yml`이다.

문제 확인은 선택한 구성과 같은 `-f` 목록으로 `ps`, `logs --tail 80 api`, `stop`을 실행한다. DB를 유지할 때 `down -v`를 사용하지 않는다.
