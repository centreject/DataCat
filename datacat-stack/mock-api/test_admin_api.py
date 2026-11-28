"""시험용 관리 API의 접근 차단과 부작용을 검사한다. 실제 FCM은 호출하지 않는다."""

import importlib
import logging
import os
import sys
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

import push

logging.getLogger("httpx").setLevel(logging.WARNING)
ADMIN_ROUTES = (("GET", "/api/v1/_mock/push"),
                ("POST", "/api/v1/_mock/push-test"),
                ("POST", "/api/v1/_mock/visits"))
TEST_KEY = "unit-test-key-never-use-in-production"


class AdminApiTests(unittest.TestCase):
    def make_client(self, key=""):
        sender = Mock(spec=push.PushSender)
        sender.enabled = False
        sender.problem = None
        sender.token_count.return_value = 1
        sender.status.return_value = {"enabled": False, "tokens": [], "lastResult": None}
        with patch.dict(os.environ, {"MOCK_ADMIN_API_KEY": key,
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

    def test_admin_routes_are_closed_when_key_is_unset(self):
        client = self.make_client()
        for method, path in ADMIN_ROUTES:
            with self.subTest(path=path):
                response = client.request(method, path)
                self.assertEqual(response.status_code, 404)
        self.assert_no_admin_effects()

    def test_blank_key_is_closed_even_with_a_header(self):
        client = self.make_client("   ")
        response = client.get("/api/v1/_mock/push", headers={"X-Api-Key": TEST_KEY})
        self.assertEqual(response.status_code, 404)
        self.assert_no_admin_effects()

    def test_missing_or_wrong_key_cannot_read_or_trigger_admin_routes(self):
        client = self.make_client(TEST_KEY)
        for headers in ({}, {"X-Api-Key": "wrong"}):
            for method, path in ADMIN_ROUTES:
                with self.subTest(path=path, headers=headers):
                    response = client.request(method, path, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.json()["code"], "UNAUTHORIZED")
        self.assert_no_admin_effects()

    def test_query_parameter_does_not_authorize_a_request(self):
        client = self.make_client(TEST_KEY)
        response = client.post("/api/v1/_mock/visits", params={"api_key": TEST_KEY})
        self.assertEqual(response.status_code, 401)
        self.assert_no_admin_effects()

    def test_encoded_prefix_and_trailing_slash_are_protected(self):
        client = self.make_client(TEST_KEY)
        for path in ("/api/v1/%5Fmock/push", "/api/v1/_mock/push/", "/api/v1/_mock/future"):
            with self.subTest(path=path):
                self.assertEqual(client.get(path).status_code, 401)
        self.assert_no_admin_effects()

    def test_authorized_status_works_without_echoing_the_key(self):
        client = self.make_client(TEST_KEY)
        response = client.get("/api/v1/_mock/push", headers={"x-api-key": TEST_KEY})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(TEST_KEY, response.text)
        self.sender.status.assert_called_once()

    def test_authorized_visit_creates_one_event_and_notifies_once(self):
        client = self.make_client(TEST_KEY)
        response = client.post("/api/v1/_mock/visits", headers={"X-Api-Key": TEST_KEY})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.api._extra), 1)
        self.sender.notify_event.assert_called_once()

    def test_authorized_push_test_is_queued_once(self):
        client = self.make_client(TEST_KEY)
        response = client.post("/api/v1/_mock/push-test", headers={"X-Api-Key": TEST_KEY})
        self.assertEqual(response.status_code, 200)
        self.sender.send_test.assert_called_once()

    def test_authorized_push_without_devices_keeps_no_device_error(self):
        client = self.make_client(TEST_KEY)
        self.sender.token_count.return_value = 0
        response = client.post("/api/v1/_mock/push-test", headers={"X-Api-Key": TEST_KEY})
        self.assertEqual(response.status_code, 409)
        self.sender.send_test.assert_not_called()

    def test_public_reads_work_with_or_without_an_admin_key(self):
        for key in ("", TEST_KEY):
            client = self.make_client(key)
            for path in ("/health", "/api/v1/events", "/api/v1/events/112", "/api/v1/presets"):
                with self.subTest(key_set=bool(key), path=path):
                    self.assertEqual(client.get(path).status_code, 200)

    def test_normal_token_registration_does_not_require_admin_key(self):
        client = self.make_client(TEST_KEY)
        response = client.post("/api/v1/push-tokens", json={"deviceToken": "fake-token", "platform": "ANDROID"})
        self.assertEqual(response.status_code, 201)
        self.sender.register.assert_called_once_with("fake-token", "ANDROID")


if __name__ == "__main__":
    unittest.main()
