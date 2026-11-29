"""DataCat 목업 API — Spring Boot 가 완성되기 전까지 API 명세 v1.4 9·10장대로 응답한다.

앱 담당·Pi 담당이 서버 없이 먼저 붙여 보기 위한 것. 데이터는 메모리에만 있고,
시각은 요청할 때마다 '지금' 기준으로 다시 계산해서 항상 최근 기록처럼 보인다.

  GET  /api/v1/events?page=0&size=20     목록 (9.1)
  GET  /api/v1/events/{eventId}          상세 (9.2)
  GET  /api/v1/events/{eventId}/snapshot 스냅샷 (9.3) — 목업에는 사진이 없어 404
  GET  /api/v1/presets                   프리셋 (10.1)
  POST /api/v1/push-tokens               푸시 토큰 등록 (11.1) — 저장하고, 새 방문마다 FCM 으로 보냄
  GET  /health                           상태 확인
  POST /api/v1/_mock/visits              (시연용) 방금 새 방문이 온 것처럼 하나 추가 (+ 푸시)
  GET  /api/v1/_mock/push                (시연용) 푸시 설정 상태, 등록된 기기, 마지막 발송 결과
  POST /api/v1/_mock/push-test           (시연용) 등록된 모든 기기에 테스트 알림

시연용(/api/v1/_mock/*) 주소는 집 안(localhost, 같은 와이파이)에서만 열린다. Cloudflare Tunnel 을 거쳐
들어온 요청(CF-Connecting-IP 헤더가 붙음)은 403 으로 막는다. 밖에서 꼭 써야 하면 .env 에
MOCK_ADMIN_KEY 를 정하고 요청에 X-Mock-Key 헤더로 같은 값을 보낸다.

푸시: Firebase 서비스 계정 키를 FCM_CREDENTIALS_FILE(기본 /secrets/firebase-service-account.json)에
두면 켜진다. 키가 없어도 서버는 뜨고 토큰만 저장한다. 자세한 건 datacat-stack/PUSH.md.

환경변수 MOCK_AUTO_VISIT_SECONDS (기본 180): 이 간격마다 새 방문이 저절로 하나씩 생긴다.
환경변수 MOCK_RECEPTION_SECONDS (기본 20): 사람 방문은 처음에 "응대 중"(WAITING_AUDIO)으로 만들고
이 시간이 지나면 음성 결과가 나온 것처럼 분류를 채운다 (판정표 표 A → 표 C, 푸시도 같은 태그로 갱신). 0 이면 바로 완료.
앱의 자동 새로고침(15초)과 "새 방문" 알림을 시연하기 위한 것. 0 이면 끈다.
"""
from __future__ import annotations

import asyncio
import logging
import os
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

import hmac

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

import push

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

KST = timezone(timedelta(hours=9))
pusher = push.from_env()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # 자동 방문을 제때 만들어야 푸시도 제때 간다 (요청이 없어도 5초마다 확인)
    async def ticker():
        while True:
            await asyncio.sleep(5)
            _catch_up_auto_visits()

    task = asyncio.create_task(ticker()) if _AUTO_SECONDS > 0 else None
    yield
    if task:
        task.cancel()


app = FastAPI(title="DataCat mock API", version="1.5-mock", lifespan=lifespan)


def _error(status: int, code: str, message: str) -> JSONResponse:
    # API 명세 12장 오류 형식
    return JSONResponse(status_code=status, content={"code": code, "message": message})


_MOCK_PREFIX = "/api/v1/_mock/"
_ADMIN_KEY = os.environ.get("MOCK_ADMIN_KEY", "").strip()


def mock_allowed(headers) -> bool:
    """시연용 주소를 열어도 되는 요청인지. 터널을 거치지 않은 요청이거나 관리 키가 맞으면 허용"""
    if not headers.get("cf-connecting-ip"):
        return True
    given = headers.get("x-mock-key", "")
    return bool(_ADMIN_KEY) and hmac.compare_digest(given.encode(), _ADMIN_KEY.encode())


@app.middleware("http")
async def guard_mock_routes(request: Request, call_next):
    if request.url.path.startswith(_MOCK_PREFIX) and not mock_allowed(request.headers):
        return _error(403, "MOCK_LOCAL_ONLY", "시험용 기능은 서버와 같은 네트워크에서만 쓸 수 있어요.")
    return await call_next(request)


# (eventId, 몇 분 전 | (며칠 전, 시, 분), 머문 초, 필드들)
_SEED: list[tuple[int, object, int, dict]] = [
    (112, 4, 22, dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="DELIVERY",
                      summary="치킨 배달 문 앞 보관", transcript="배민 주문하신 치킨 왔습니다. 문 앞에 두고 갈게요.",
                      mainCategory="배송", subCategory="음식 배달", responsePolicy="일반 접수",
                      reason="음식명(치킨)과 배달 앱 이름이 함께 언급됨")),
    (111, 52, 3, dict(triggerType="TOF", eventType="UNATTENDED_DELIVERY",
                      mainCategory="물품만 있음", subCategory="택배", responsePolicy="무응답",
                      reason="사람 없음 + 물품 감지 → 출력 없이 스냅샷만 기록")),
    (110, 135, 41, dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="SERVICE_VISIT",
                        summary="가스 안전점검 재방문 예정",
                        transcript="안녕하세요, 도시가스 안전점검 나왔습니다. 안 계셔서 다음 주 화요일 오전에 다시 방문드릴게요.",
                        mainCategory="작업 방문", subCategory="검침·안전점검", responsePolicy="일반 접수",
                        reason="예약 여부를 확인할 수 없어 사용자 확인 필요", needsReview=True)),
    (109, 308, 9, dict(triggerType="TOF", eventType="VISITOR_TIMEOUT", transcript="",
                       mainCategory="기타·판단 불가", responsePolicy="무응답", processingStatus="무응답",
                       reason="안내 음성 출력 후 발화 없이 이탈")),
    (108, (1, 19, 40), 18, dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="PERSONAL_VISIT",
                                summary="친구 민지, 전화 요청", transcript="민지인데요, 연락이 안 돼서 와봤어. 이따 전화 줘!",
                                mainCategory="개인 방문", subCategory="지인", responsePolicy="일반 접수",
                                reason="이름과 함께 지인임을 밝힘")),
    (107, (1, 14, 12), 35, dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="SOLICITATION",
                                summary="인터넷 통신사 변경 권유",
                                transcript="안녕하세요, 이번에 이 동 인터넷 바꾸시면 석 달 무료로 해드리고 있어서요. 전단지 꽂아두고 갈게요.",
                                mainCategory="영업·홍보 방문", subCategory="판매·영업", responsePolicy="일반 접수",
                                reason="통신사 변경·가입 권유 표현")),
    (106, (1, 11, 3), 2, dict(triggerType="TOF", eventType="UNATTENDED_DELIVERY",
                              mainCategory="물품만 있음", subCategory="택배", responsePolicy="무응답",
                              reason="사람 없음 + 물품 감지")),
    (105, (1, 9, 20), 5, dict(triggerType="TOF", status="FAILED", responsePolicy="장애 안내",
                              processingStatus="서버 장애",
                              reason="분석 서버 응답 시간 초과 — 기기가 오류 안내 후 세션을 닫음")),
    (104, (2, 21, 5), 27, dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="PICKUP",
                               summary="반품 상품 회수", transcript="반품 회수하러 왔습니다. 문 앞에 있는 박스 가져갈게요.",
                               mainCategory="수거", subCategory="반품·교환 수거", responsePolicy="일반 접수",
                               reason="반품·회수 표현")),
    (103, (2, 16, 30), 190, dict(triggerType="TOF", eventType="VISITOR_ACCEPTED", transcript="",
                                 mainCategory="안전 확인 필요", subCategory="장시간 체류", responsePolicy="일반 접수",
                                 reason="3분 넘게 머물렀지만 용건을 말하지 않음", needsReview=True)),
    (102, (2, 10, 15), 14, dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="WRONG_VISIT",
                                summary="호수 착오, 505호 배송", transcript="아 죄송합니다, 503호가 아니라 505호네요.",
                                mainCategory="잘못 방문", subCategory="주소 착오", responsePolicy="일반 접수",
                                reason="동·호수가 다르다고 말함")),
    (101, (3, 18, 2), 12, dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="DELIVERY",
                               summary="택배 문 앞 보관", transcript="택배입니다. 문 앞에 놓고 갈게요.",
                               mainCategory="배송", subCategory="택배", responsePolicy="일반 접수",
                               reason="택배·문 앞 보관 표현")),
]


# ── 시연용 새 방문 ──────────────────────────────────────────
_ARRIVALS: list[dict] = [
    dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="DELIVERY", summary="택배 문 앞 보관",
         transcript="CJ대한통운입니다. 택배 문 앞에 두고 갈게요.", mainCategory="배송", subCategory="택배",
         responsePolicy="일반 접수", reason="택배사 이름과 문 앞 보관 표현", _stay=19),
    dict(triggerType="TOF", eventType="UNATTENDED_DELIVERY", mainCategory="물품만 있음", subCategory="음식 배달",
         responsePolicy="무응답", reason="사람 없음 + 음식 봉투 감지", _stay=3),
    dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="PERSONAL_VISIT", summary="이웃 302호, 소음 문의",
         transcript="302호인데요, 저녁에 공사 소리가 나서 언제까지인지 여쭤보려고 왔어요.",
         mainCategory="개인 방문", subCategory="이웃", responsePolicy="일반 접수", reason="같은 동 주민임을 밝힘", _stay=24),
    dict(triggerType="BUTTON", eventType="VISITOR_ACCEPTED", purpose="PUBLIC_EMERGENCY", summary="아래층 누수, 긴급 점검 요청",
         transcript="관리사무소입니다. 아래층 천장에서 물이 새서 급하게 확인이 필요합니다. 연락 부탁드려요.",
         mainCategory="공공·긴급 방문", subCategory="긴급 상황", responsePolicy="긴급 알림",
         reason="누수와 긴급 확인 요청을 명확히 언급", needsReview=True, _stay=31),
]
_AUTO_SECONDS = int(os.environ.get("MOCK_AUTO_VISIT_SECONDS", "180"))
_RECEPTION_SECONDS = int(os.environ.get("MOCK_RECEPTION_SECONDS", "20"))
# 음성 결과가 나오기 전에는 비워 두는 값 (판정표 표 A의 A1·A2)
_VOICE_FIELDS = ("eventType", "purpose", "summary", "transcript", "mainCategory", "subCategory", "needsReview")
_extra: list[dict] = []
_next_id = 200
_next_auto = datetime.now(KST) + timedelta(seconds=_AUTO_SECONDS) if _AUTO_SECONDS > 0 else None
_visit_lock = threading.RLock()  # 요청 스레드와 자동 방문 타이머가 동시에 만들지 않게


def _add_visit(at: datetime, notify: bool = True) -> dict:
    with _visit_lock:
        e = _make_visit(at)
    if notify:
        pusher.notify_event(e)
    return e


def _make_visit(at: datetime) -> dict:
    global _next_id
    tpl = dict(_ARRIVALS[(_next_id - 200) % len(_ARRIVALS)])
    stay = tpl.pop("_stay")
    at = at.replace(microsecond=0)
    e = {
        "eventId": _next_id, "deviceId": "door-01", "triggerType": "TOF", "eventType": None, "purpose": None,
        "summary": None, "transcript": None, "status": "COMPLETED", "snapshotUrl": None,
        "occurredAt": at.isoformat(), "endedAt": (at + timedelta(seconds=stay)).isoformat(), "needsReview": False,
    }
    e.update(tpl)
    e.setdefault("processingStatus", "정상")
    _next_id += 1

    # 사람 방문이고 방금 온 것이면: 먼저 "응대 중"으로 두고, 잠시 뒤 음성 결과로 채운다
    is_reception = tpl.get("eventType") == "VISITOR_ACCEPTED"
    fresh = (datetime.now(KST) - at).total_seconds() < _RECEPTION_SECONDS
    if is_reception and _RECEPTION_SECONDS > 0 and fresh:
        final = {k: e.get(k) for k in (*_VOICE_FIELDS, "reason", "processingStatus", "responsePolicy", "endedAt")}
        e.update({k: None for k in _VOICE_FIELDS})
        e.update(status="WAITING_AUDIO", endedAt=None, needsReview=False, responsePolicy="일반 접수",
                 reason="호출벨로 음성 접수 시작" if e["triggerType"] == "BUTTON" else "사람 감지 후 음성 접수 시작")
        timer = threading.Timer(_RECEPTION_SECONDS, _finish_reception, args=(e, final))
        timer.daemon = True
        timer.start()

    _extra.append(e)
    del _extra[:-50]  # 메모리에 최대 50건만
    return e


def _finish_reception(e: dict, final: dict) -> None:
    """음성 분석 결과가 나온 것처럼 분류를 채우고, 같은 태그로 푸시를 갱신한다 (판정표 표 C)."""
    with _visit_lock:
        e.update(final)
        e["status"] = "COMPLETED"
    pusher.notify_event(e)


def _catch_up_auto_visits() -> None:
    """요청이 올 때 지나간 주기만큼 새 방문을 만들어 둔다 (별도 스레드 없이)."""
    global _next_auto
    if _next_auto is None:
        return
    with _visit_lock:
        now = datetime.now(KST)
        missed = []
        while _next_auto <= now:
            missed.append(_add_visit(_next_auto, notify=False))
            _next_auto += timedelta(seconds=_AUTO_SECONDS)
    # 서버가 오래 멈춰 있다 깨어나도 알림은 가장 최근 것 하나만
    if missed:
        pusher.notify_event(missed[-1])


def _events() -> list[dict]:
    _catch_up_auto_visits()
    now = datetime.now(KST).replace(microsecond=0)
    out = [dict(e) for e in _extra]
    for event_id, when, stay, fields in _SEED:
        if isinstance(when, tuple):
            days, hour, minute = when
            at = (now - timedelta(days=days)).replace(hour=hour, minute=minute, second=0)
        else:
            at = now - timedelta(minutes=when)
        e = {
            "eventId": event_id,
            "deviceId": "door-01",
            "triggerType": "TOF",
            "eventType": None,
            "purpose": None,
            "summary": None,
            "transcript": None,
            "status": "COMPLETED",
            "snapshotUrl": None,  # 목업에는 사진이 없다 → 앱이 현관 그림으로 대신 그림
            "occurredAt": at.isoformat(),
            "endedAt": (at + timedelta(seconds=stay)).isoformat(),
            "needsReview": False,
        }
        e.update(fields)
        out.append(e)
    out.sort(key=lambda e: e["occurredAt"], reverse=True)
    return out


def _summary(e: dict) -> dict:
    # 목록 응답(9.1)에는 전사문을 넣지 않는다 — 상세에서만 내려준다
    return {k: v for k, v in e.items() if k not in ("transcript", "triggerType", "endedAt")}


@app.get("/api/v1/events")
def list_events(page: int = 0, size: int = 20):
    if page < 0 or not 1 <= size <= 100:
        return _error(400, "INVALID_REQUEST", "page 는 0 이상, size 는 1~100 이어야 합니다.")
    events = _events()
    return {
        "content": [_summary(e) for e in events[page * size:(page + 1) * size]],
        "page": page,
        "size": size,
        "totalElements": len(events),
    }


@app.get("/api/v1/events/{event_id}")
def get_event(event_id: int):
    for e in _events():
        if e["eventId"] == event_id:
            return e
    return _error(404, "NOT_FOUND", "기록을 찾을 수 없어요.")


@app.get("/api/v1/events/{event_id}/snapshot")
def get_snapshot(event_id: int):
    return _error(404, "NOT_FOUND", "목업 서버에는 스냅샷이 없어요.")


@app.get("/api/v1/presets")
def presets():
    return [
        {"presetId": 1, "type": "GREETING", "text": "마이크에 말씀해 주세요."},
        {"presetId": 2, "type": "COMPLETION", "text": "접수되었습니다."},
        {"presetId": 3, "type": "FALLBACK", "text": "일시적인 오류로 접수할 수 없습니다. 잠시 후 다시 시도해 주세요."},
    ]


@app.post("/api/v1/push-tokens", status_code=201)
def register_push_token(body: dict):
    token = str(body.get("deviceToken") or "").strip()
    platform = str(body.get("platform") or "").upper()
    if not token or len(token) > 4096:
        return _error(400, "INVALID_REQUEST", "deviceToken 이 비어 있거나 너무 깁니다.")
    if platform not in push.PLATFORMS:
        return _error(400, "INVALID_REQUEST", "platform 은 ANDROID, IOS, WEB 중 하나여야 합니다.")
    pusher.register(token, platform)
    return {"registered": True, "platform": platform, "pushEnabled": pusher.enabled}


@app.get("/api/v1/_mock/push")
def push_status():
    return pusher.status()


@app.post("/api/v1/_mock/push-test")
def push_test():
    if pusher.token_count() == 0:
        return _error(409, "NO_DEVICE", "등록된 휴대폰이 없어요. 앱에서 데모 모드를 끄고 이 서버 주소로 연결해 주세요.")
    latest = _events()[0]
    pusher.send_test(str(latest["eventId"]), "테스트 알림", "DataCat 푸시가 잘 도착했어요. 누르면 최근 방문이 열려요.")
    return {"queued": True, "devices": pusher.token_count(), "pushEnabled": pusher.enabled, "problem": pusher.problem}


@app.post("/api/v1/_mock/visits", status_code=201)
def mock_new_visit():
    return _add_visit(datetime.now(KST))


@app.get("/health")
def health():
    return {"status": "ok", "profile": "mock", "push": pusher.enabled}
