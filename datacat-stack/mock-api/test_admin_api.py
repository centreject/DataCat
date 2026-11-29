"""PR #33의 내부 시연 허용·터널 차단 정책과 부작용을 검사한다. 실제 FCM은 호출하지 않는다."""

import importlib
import logging
import os
import sys
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

import push

logging.getLogger("httpx").setLevel(logging.WARNING)
ADMIN_ROUTES = (("GET", "/api/v1/_mock/push", 200),
                ("POST", "/api/v1/_mock/push-test", 200),
                ("POST", "/api/v1/_mock/visits", 201))
TEST_KEY = "unit-test-key-never-use-in-production"
TUNNEL_HEADERS = {"CF-Connecting-IP": "203.0.113.10"}


class AdminApiTests(unittest.TestCase):
    def make_client(self, key=""):
        sender = Mock(spec=push.PushSender)
        sender.enabled = False
        sender.problem = None
        sender.token_count.return_value = 1
        sender.status.return_value = {"enabled": False, "tokens": [], "lastResult": None}
        with patch.dict(os.environ, {"MOCK_ADMIN_KEY": key,
                                     "MOCK_AUTO_VISIT_SECONDS": "0",
                                     "MOCK_RECEPTION_SECONDS": "0"}), \
                patch.object(push, "from_env", return_value=sender):
            module = sys.modules.get("main")
            self.api = importlib.reload(module) if module else importlib.import_module("main")
        self.sender = sender
        client = TestClient(self.api.app)
        self.addCleanup(client.close)
        return client

    def assert_no_admin_effects(self):
        self.sender.status.assert_not_called()
        self.sender.send_test.assert_not_called()
        self.sender.notify_event.assert_not_called()
        self.assertEqual(self.api._extra, [])

    def test_local_admin_routes_work_without_a_key_header(self):
        # 앱의 테스트 방문 버튼은 키를 보내지 않는다. 키를 설정해도 내부 시연은 유지한다.
        for key in ("", TEST_KEY):
            client = self.make_client(key)
            for method, path, status in ADMIN_ROUTES:
                with self.subTest(key_set=bool(key), path=path):
                    self.assertEqual(client.request(method, path).status_code, status)
            self.assertEqual(len(self.api._extra), 1)
            self.sender.status.assert_called_once()
            self.sender.send_test.assert_called_once()
            self.sender.notify_event.assert_called_once()

    def test_tunnel_is_closed_when_key_is_unset_or_blank(self):
        for key in ("", "   "):
            client = self.make_client(key)
            for extra in ({}, {"X-Mock-Key": TEST_KEY}):
                for method, path, _ in ADMIN_ROUTES:
                    with self.subTest(key=repr(key), path=path, supplied=bool(extra)):
                        response = client.request(method, path, headers={**TUNNEL_HEADERS, **extra})
                        self.assertEqual(response.status_code, 403)
                        self.assertEqual(response.json()["code"], "MOCK_LOCAL_ONLY")
            self.assert_no_admin_effects()

    def test_tunnel_missing_or_wrong_key_cannot_read_or_trigger_admin_routes(self):
        client = self.make_client(TEST_KEY)
        for extra in ({}, {"X-Mock-Key": "wrong"}, {"X-Api-Key": TEST_KEY}):
            for method, path, _ in ADMIN_ROUTES:
                with self.subTest(path=path, extra=extra):
                    response = client.request(method, path, headers={**TUNNEL_HEADERS, **extra})
                    self.assertEqual(response.status_code, 403)
            self.assert_no_admin_effects()

    def test_query_parameter_does_not_authorize_a_tunnel_request(self):
        client = self.make_client(TEST_KEY)
        for parameter in ("api_key", "MOCK_ADMIN_KEY", "X-Mock-Key"):
            response = client.post("/api/v1/_mock/visits", headers=TUNNEL_HEADERS,
                                   params={parameter: TEST_KEY})
            self.assertEqual(response.status_code, 403)
        self.assert_no_admin_effects()

    def test_encoded_prefix_and_trailing_slash_are_protected_on_the_tunnel(self):
        client = self.make_client(TEST_KEY)
        for path in ("/api/v1/%5Fmock/push", "/api/v1/_mock/push/", "/api/v1/_mock/future"):
            with self.subTest(path=path):
                self.assertEqual(client.get(path, headers=TUNNEL_HEADERS).status_code, 403)
        self.assert_no_admin_effects()

    def test_authorized_tunnel_status_works_without_echoing_the_key(self):
        # HTTP 헤더 대소문자와 환경변수 앞뒤 공백도 확인한다.
        client = self.make_client("  " + TEST_KEY + "  ")
        response = client.get("/api/v1/_mock/push",
                              headers={"cf-connecting-ip": "203.0.113.10", "x-mock-key": TEST_KEY})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(TEST_KEY, response.text)
        self.sender.status.assert_called_once()

    def test_authorized_tunnel_visit_creates_one_event_and_notifies_once(self):
        client = self.make_client(TEST_KEY)
        response = client.post("/api/v1/_mock/visits",
                               headers={**TUNNEL_HEADERS, "X-Mock-Key": TEST_KEY})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.api._extra), 1)
        self.sender.notify_event.assert_called_once()

    def test_authorized_tunnel_push_test_is_queued_once(self):
        client = self.make_client(TEST_KEY)
        response = client.post("/api/v1/_mock/push-test",
                               headers={**TUNNEL_HEADERS, "X-Mock-Key": TEST_KEY})
        self.assertEqual(response.status_code, 200)
        self.sender.send_test.assert_called_once()

    def test_local_and_authorized_tunnel_push_without_devices_keep_no_device_error(self):
        for headers in ({}, {**TUNNEL_HEADERS, "X-Mock-Key": TEST_KEY}):
            client = self.make_client(TEST_KEY)
            self.sender.token_count.return_value = 0
            response = client.post("/api/v1/_mock/push-test", headers=headers)
            self.assertEqual(response.status_code, 409)
            self.sender.send_test.assert_not_called()

    def test_public_reads_work_locally_and_through_the_tunnel(self):
        for key in ("", TEST_KEY):
            client = self.make_client(key)
            for headers in ({}, TUNNEL_HEADERS):
                for path in ("/health", "/api/v1/events", "/api/v1/events/112", "/api/v1/presets"):
                    with self.subTest(key_set=bool(key), path=path, tunnel=bool(headers)):
                        self.assertEqual(client.get(path, headers=headers).status_code, 200)
            self.assert_no_admin_effects()

    def test_normal_token_registration_does_not_require_an_admin_key(self):
        for headers in ({}, TUNNEL_HEADERS):
            client = self.make_client(TEST_KEY)
            response = client.post("/api/v1/push-tokens", headers=headers,
                                   json={"deviceToken": "fake-token", "platform": "ANDROID"})
            self.assertEqual(response.status_code, 201)
            self.sender.register.assert_called_once_with("fake-token", "ANDROID")
            self.assert_no_admin_effects()


if __name__ == "__main__":
    unittest.main()
