import json
import logging
from unittest import mock

from django.db import OperationalError
from django.test import SimpleTestCase, TestCase
from pythonjsonlogger.json import JsonFormatter

from config.logging_utils import RequestIDFilter, request_id_var


class HealthEndpointTests(TestCase):
    def test_liveness_does_not_touch_dependencies(self):
        response = self.client.get("/health/live/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_readiness_reports_database_and_cache(self):
        response = self.client.get("/health/ready/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "checks": {"database": "ok", "cache": "ok"}},
        )

    def test_readiness_returns_503_when_database_is_down(self):
        with mock.patch("config.health.connection") as broken:
            broken.cursor.side_effect = OperationalError("down")
            with self.assertLogs("config.health", level="ERROR"):
                response = self.client.get("/health/ready/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["checks"]["database"], "error")
        self.assertEqual(response.json()["checks"]["cache"], "ok")

    def test_readiness_returns_503_when_cache_is_down(self):
        with mock.patch("config.health.cache") as broken:
            broken.set.side_effect = ConnectionError("down")
            with self.assertLogs("config.health", level="ERROR"):
                response = self.client.get("/health/ready/")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["checks"]["cache"], "error")

    def test_health_endpoints_only_accept_get(self):
        self.assertEqual(self.client.post("/health/live/").status_code, 405)
        self.assertEqual(self.client.post("/health/ready/").status_code, 405)

    def test_health_responses_are_not_cacheable(self):
        response = self.client.get("/health/live/")

        self.assertIn("no-store", response["Cache-Control"])


class RequestIDTests(TestCase):
    def test_response_contains_generated_request_id(self):
        response = self.client.get("/health/live/")

        self.assertRegex(response["X-Request-ID"], r"^[0-9a-f]{32}$")

    def test_valid_incoming_request_id_is_preserved(self):
        response = self.client.get("/health/live/", headers={"X-Request-ID": "trace-abc.123"})

        self.assertEqual(response["X-Request-ID"], "trace-abc.123")

    def test_request_id_stays_available_for_logging_after_the_response(self):
        self.client.get("/health/live/", headers={"X-Request-ID": "trace-xyz"})

        self.assertEqual(request_id_var.get(), "trace-xyz")

    def test_invalid_incoming_request_id_is_replaced(self):
        response = self.client.get("/health/live/", headers={"X-Request-ID": "bad id\twith space"})

        self.assertRegex(response["X-Request-ID"], r"^[0-9a-f]{32}$")


class JsonLoggingTests(SimpleTestCase):
    def test_log_record_is_json_with_request_id_and_extra_fields(self):
        record = logging.LogRecord(
            "bookings.services", logging.INFO, __file__, 1, "registration created", (), None
        )
        record.event_id = 7
        token = request_id_var.set("req-42")
        try:
            RequestIDFilter().filter(record)
        finally:
            request_id_var.reset(token)
        formatter = JsonFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s %(request_id)s",
            rename_fields={"asctime": "timestamp", "levelname": "level", "name": "logger"},
        )

        payload = json.loads(formatter.format(record))

        self.assertEqual(payload["level"], "INFO")
        self.assertEqual(payload["logger"], "bookings.services")
        self.assertEqual(payload["message"], "registration created")
        self.assertEqual(payload["request_id"], "req-42")
        self.assertEqual(payload["event_id"], 7)
        self.assertIn("timestamp", payload)
