from types import SimpleNamespace

from django.conf import settings
from django.test import SimpleTestCase

from config.celery import attach_request_id, restore_request_id
from config.logging_utils import request_id_var


class CeleryRequestIdPropagationTests(SimpleTestCase):
    def test_publish_hook_copies_request_id_into_task_headers(self):
        token = request_id_var.set("req-from-web")
        try:
            headers = {}
            attach_request_id(headers=headers)
        finally:
            request_id_var.reset(token)

        self.assertEqual(headers["request_id"], "req-from-web")

    def test_worker_hook_restores_request_id_from_task_request(self):
        task = SimpleNamespace(request=SimpleNamespace(request_id="req-from-web"))
        token = request_id_var.set("-")
        try:
            restore_request_id(task=task)
            restored = request_id_var.get()
        finally:
            request_id_var.reset(token)

        self.assertEqual(restored, "req-from-web")

    def test_worker_hook_keeps_current_value_when_header_is_missing(self):
        task = SimpleNamespace(request=SimpleNamespace(request_id=None))
        token = request_id_var.set("already-set")
        try:
            restore_request_id(task=task)
            kept = request_id_var.get()
        finally:
            request_id_var.reset(token)

        self.assertEqual(kept, "already-set")


class CeleryConfigurationTests(SimpleTestCase):
    def test_tasks_run_eagerly_in_tests(self):
        self.assertTrue(settings.CELERY_TASK_ALWAYS_EAGER)

    def test_reminder_dispatch_is_scheduled(self):
        entry = settings.CELERY_BEAT_SCHEDULE["dispatch-event-reminders"]

        self.assertEqual(entry["task"], "bookings.tasks.dispatch_event_reminders")

    def test_demo_refresh_is_scheduled(self):
        entry = settings.CELERY_BEAT_SCHEDULE["refresh-demo-data"]

        self.assertEqual(entry["task"], "events.tasks.refresh_demo_data")
