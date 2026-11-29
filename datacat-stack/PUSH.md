# 푸시 알림 (FCM)

새 방문이 생기면 앱을 닫아 둔 상태에서도 휴대폰에 알림이 온다. API 명세 11장 기준.

Spring과 목업 API 모두 휴대폰 토큰 등록 및 방문 푸시를 구현한 상태다. 같은 Firebase 프로젝트를 사용해도 서버 DB/토큰 저장소는 별개이므로 서버를 바꾸면 앱에서 토큰을 다시 등록한다.

## 1. Firebase 프로젝트 만들기

1. https://console.firebase.google.com 에서 프로젝트 추가 (이름 `datacat`, 애널리틱스는 꺼도 됨)
2. 안드로이드 앱 추가
   - 패키지 이름: `com.teamdatacat.datacat_frontdoor`
   - 앱 닉네임 `DataCat 현관`, SHA-1은 비워 둠
   - `google-services.json`을 받아서 `app/datacat_frontdoor/firebase/`에 넣기
   - Gradle 설정 단계는 건너뛰어도 됨 (빌드 스크립트에서 처리)
3. 프로젝트 설정 → 서비스 계정에서 발급한 서버용 비공개 키는 저장소 밖에 둔다. 예: `C:/springproject/datacat-secrets/firebase-service-account.json`. 기존 목업 환경은 `datacat-stack/secrets/` 읽기 전용 마운트도 지원한다.

두 파일 모두 .gitignore에 들어가 있다. 서비스 계정 키가 유출되면 누구나 우리 앱으로 푸시를 보낼 수 있으니 카톡이나 깃허브에 올리지 않는다.

## 2. 서버의 푸시 설정

### 실제 Spring (권장 구성)

```powershell
cd C:\springproject\DataCat\datacat-stack
$env:DATACAT_TEST_FCM_KEY_FILE = 'C:/springproject/datacat-secrets/firebase-service-account.json'
if (-not (Test-Path -LiteralPath $env:DATACAT_TEST_FCM_KEY_FILE -PathType Leaf)) { throw '키 파일 경로를 확인하세요.' }
docker compose -f docker-compose.server.yml -f docker-compose.server-fcm.yml config --quiet
docker compose -f docker-compose.server.yml -f docker-compose.server-fcm.yml up -d --build --wait --wait-timeout 300
docker compose -f docker-compose.server.yml -f docker-compose.server-fcm.yml exec -T api printenv FCM_ENABLED
```

마지막 출력이 `true`인지 확인한다. 기본 파일만 실행하면 푸시는 꺼진다. 이후 실행에도 두 `-f` 파일을 유지한다. 웹 앱도 실행 중이면 `docker-compose.server-app.yml`도 같은 목록에 유지한다. 앱의 API 주소는 `http://서버PC의IPv4:18080`이다.

기존 `datacat` Spring 환경은 `docker-compose.yml` + `docker-compose.spring.yml` + `docker-compose.server-fcm.yml`을 쓰고 `--profile backend`를 함께 지정한다. 기존 프로젝트·포트·볼륨을 유지한다. 기본 API 포트는 8080이다.

### 목업 서버

`docker-compose.yml`의 `secrets/firebase-service-account.json`이 유효하면 목업 푸시가 켜진다. `/health`의 `push`로 확인한다. Spring의 FCM overlay는 목업 서버를 위한 설정이 아니다.

목업 관리 경로 `/api/v1/_mock/*`는 내부 주소로 직접 연결하면 관리 키 없이 열린다. Cloudflare Tunnel 요청은 기본 403이며, `MOCK_ADMIN_KEY`와 일치하는 `X-Mock-Key` 헤더가 있을 때만 예외로 허용한다. 자세한 요청 방법은 [README](README.md#목업-시연과-시험용-api-보호)를 따른다.

## 3. 안드로이드 앱 빌드

Docker Desktop만 있으면 된다.

```powershell
cd D:\GitHub\DataCat\datacat-stack
powershell -ExecutionPolicy Bypass -File .\build-apk.ps1
```

- 처음에는 SDK와 Gradle을 받느라 10~20분 정도 걸리고, 이후에는 몇 분이면 된다.
- 결과 파일: `app\datacat_frontdoor\dist\datacat-frontdoor.apk`
- 기본 서버 주소는 `https://api.teamdatacat.com`이다. 다른 서버로 테스트할 때는 `-Api http://192.168.0.12:18080`처럼 실제 서버 주소와 포트를 붙인다.
- 처음 빌드하면 `app\datacat_frontdoor\android\` 폴더가 생긴다. 커밋해 두면 이후에도 같은 설정으로 빌드된다.

## 4. 휴대폰 확인

1. APK를 휴대폰에 옮겨서 설치 (출처를 알 수 없는 앱 허용 필요할 수 있음)
2. 앱 실행 후 알림 허용
3. 설정 → 휴대폰 푸시 알림이 "켜짐 · 사용 중인 서버에 등록됐어요"인지 확인
4. 실제 Spring은 [서버 시험 도구](README-server.md#2-사진음성종료-api-시험)로 방문을 만든다. 목업은 서버 PC와 같은 와이파이에서 앱 서버 주소를 `http://서버PC의IPv4:<API_PORT>`로 지정하고 설정의 테스트 방문 버튼을 누른다. 같은 와이파이여도 외부 터널 주소를 쓰면 키 없는 시험 버튼은 403으로 차단된다.
5. 목업의 자동 방문 생성이 켜진 경우 기본 3분마다 새 방문 알림이 온다.
6. 알림을 눌러 해당 방문 상세와 서버의 방문 번호가 일치하는지 확인한다.

문제가 있을 때

| 증상 | 확인할 것 |
|---|---|
| "Firebase 설정 없이 빌드됐어요" | `firebase\google-services.json` 위치 확인 후 다시 빌드 |
| "알림 권한이 꺼져 있어요" | 휴대폰 설정 → 앱 → DataCat 현관 → 알림 켜고 앱에서 다시 시도 |
| "등록하지 못했어요" | 데모 모드와 서버 주소 확인. Spring은 `/api/v1/presets`, 목업은 `/health` 응답 확인 |
| 등록은 됐는데 알림이 안 옴 | Spring은 FCM_ENABLED와 api 로그 확인. 목업은 서버 PC에서 `http://localhost:<API_PORT>/api/v1/_mock/push`의 enabled, lastResult 확인 |
| 다시 빌드한 APK가 설치 안 됨 | 기존 앱 삭제 후 설치 (서명 키가 바뀐 경우) |

`/api/v1/_mock/push`는 내부 주소로 열면 휴대폰 수·마지막 발송 결과·실패 이유를 반환한다. 토큰은 앞뒤 일부만 표시되지만 응답에 포함된 프로젝트 정보나 파일 경로는 공개하지 않는다.

`/api/v1/_mock/*`의 차단은 PR #33이 담당한다. 터널을 통한 외부 요청은 403으로 차단하며, 꼭 필요한 관리 요청만 `MOCK_ADMIN_KEY`와 일치하는 `X-Mock-Key` 헤더로 허용한다. 현재 앱은 이 키를 보내지 않는다. 터널 구분은 `CF-Connecting-IP` 헤더 기준이므로 API 포트의 인터넷 직접 공개는 하지 않는다.

## 5. 알림 규칙

앱과 서버가 맞추는 메시지 규칙이다. Spring 구현은 `server/src/main/java/com/datacat/server/push/`에서 확인한다.

### 토큰 등록 (11.1)

앱이 켜질 때, 토큰이 바뀔 때, 서버 주소가 바뀔 때 보낸다. 같은 토큰이 다시 오면 덮어쓰면 된다.

```http
POST /api/v1/push-tokens
{ "deviceToken": "FCM 토큰", "platform": "ANDROID" }
→ 201
```

### 메시지 형식 (FCM HTTP v1)

```json
{
  "message": {
    "token": "FCM 토큰",
    "notification": { "title": "새 방문 · 배송", "body": "택배 문 앞 보관" },
    "data": { "type": "VISIT_EVENT", "eventId": "101", "tag": "event_101" },
    "android": {
      "priority": "HIGH",
      "collapse_key": "event_101",
      "notification": { "tag": "event_101" }
    }
  }
}
```

- `data.eventId`는 문자열로 넣는다. 앱은 알림을 누르면 이 값으로 `GET /api/v1/events/{eventId}`를 호출한다.
- 태그를 `event_{eventId}`로 고정한다. 같은 방문을 다시 보내면 새 알림이 쌓이지 않고 기존 알림 내용이 바뀐다.
- FCM이 404나 UNREGISTERED를 반환하면 앱이 삭제된 것이므로 해당 토큰을 지운다.

### 제목과 본문

목업 서버는 `mock-api/push.py`의 `visit_message`에서 만든다.

| 경우 | 제목 | 본문 |
|---|---|---|
| 응대 시작 (사람 감지, 벨) | 방문객이 왔어요 | 용건을 듣고 있어요 |
| 긴급 알림, 공공·긴급, 안전 확인 필요 | 긴급 · {세부 유형} | 요약 |
| 물품만 있음 | 물품 도착 · {세부 유형} | 판정 근거 |
| 그 밖의 방문 | 새 방문 · {상위 분류} | 요약 (없으면 판정 근거) |
| needsReview가 true | | 본문 끝에 " (확인 필요)" |

### 보내는 시점

명세 11장 기준이다. 경우별 상세 기준은 저장소의 `판정표.md` 5장에 있다.

- 1단계: 사진 분석 결과를 DB에 저장한 직후에 보낸다.
- 2단계: 음성 분석 결과가 나오면 같은 eventId로 알림 내용을 갱신한다.
- DB 저장이 끝난 뒤 비동기로 보낸다. Pi 응답이 FCM 발송을 기다리면 안 된다.
- 사람과 물품이 모두 없는 오탐에는 보내지 않는다.
- 문 앞에 남아 있는 같은 물품이 다시 찍히면 보내지 않는다. 새 배송은 배달 기사가 찍힌 방문으로 알린다. (판정표 표 A-1)
- 30초 안에 병합된 요청은 분류나 내용이 바뀐 경우에만 다시 보낸다.

## 6. Spring 적용 상태와 서버 변경 시 확인

Spring의 토큰 저장·메시지 생성·비동기 발송은 이미 구현되어 있다. 기존 코드를 복사해 새 FirebaseConfig나 토큰 테이블을 다시 만들 필요가 없다. 실행 설정은 위 2절과 `server/README.md`를 따른다.

서버 주소나 DB가 달라지면 앱을 열어 새 서버에 토큰을 등록한다. 기존 목업 토큰 파일을 Spring DB로 자동 이전하지 않는다. 시험에서는 알림 수신뿐 아니라 방문 번호·갱신 내용·상세 조회 일치도 확인한다. 실제 터널 주소의 연결 대상 전환은 해당 서버 담당자와 진행한다.

## 7. 아직 안 되는 것

- 앱의 알림·응대 정책(분류별 알림 끄기, 방해 금지 시간)은 앱 안 알림에만 적용된다. 서버에 정책 API가 생기면 서버에서 발송 여부를 판단하도록 바꾼다. (`VisitPolicy.toJson()` 형식)
- 아이폰은 애플 개발자 계정과 Mac이 필요해서 이번에는 안드로이드만 지원한다.
- 웹(app.teamdatacat.com)은 푸시를 받지 않고 기존처럼 15초마다 새 방문을 확인한다.
- 로그인 기능이 없어서 등록된 모든 휴대폰에 같은 알림이 간다. (명세상 인증은 3단계)
