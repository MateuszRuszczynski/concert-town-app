from unittest import mock

from celery.exceptions import Retry
from django.contrib.auth import get_user_model
from django.core import mail
from django.db import transaction
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from bookings import services, tasks
from bookings.models import EventRegistration
from events.models import Event

User = get_user_model()


class TaskTestCase(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            email="tasks-organizer@example.com", role=User.Role.ORGANIZER
        )
        self.attendee = User.objects.create_user(email="tasks-attendee@example.com")

    def make_event(self, title="Concert", hours=48, **extra):
        return Event.objects.create(
            title=title,
            description="Description",
            starts_at=timezone.now() + timezone.timedelta(hours=hours),
            price="10.00",
            total_seats=10,
            available_seats=10,
            location="online",
            organizer=self.organizer,
            **extra,
        )


class RegistrationConfirmationTests(TaskTestCase):
    def test_confirmation_email_is_sent_after_commit(self):
        event = self.make_event()

        with self.captureOnCommitCallbacks(execute=True):
            services.register_user(event.pk, self.attendee)

        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["tasks-attendee@example.com"])
        self.assertIn("Concert", message.subject)

    def test_no_email_when_the_transaction_is_rolled_back(self):
        event = self.make_event()

        with self.captureOnCommitCallbacks(execute=True) as callbacks:
            with self.assertRaises(RuntimeError), transaction.atomic():
                services.register_user(event.pk, self.attendee)
                raise RuntimeError

        self.assertEqual(callbacks, [])
        self.assertEqual(mail.outbox, [])
        self.assertEqual(EventRegistration.objects.count(), 0)

    def test_confirmation_is_skipped_when_registration_no_longer_exists(self):
        self.assertFalse(tasks.send_registration_confirmation(987654))

        self.assertEqual(mail.outbox, [])

    def test_failed_registration_does_not_send_email(self):
        event = self.make_event(hours=-1)

        with self.captureOnCommitCallbacks(execute=True):
            with self.assertRaises(ValidationError):
                services.register_user(event.pk, self.attendee)

        self.assertEqual(mail.outbox, [])


class EventReminderTests(TaskTestCase):
    def register(self, event, user=None):
        return EventRegistration.objects.create(event=event, user=user or self.attendee)

    def test_only_registrations_inside_the_window_are_reminded(self):
        soon = self.register(self.make_event("Soon", hours=5))
        self.register(self.make_event("Far away", hours=100))
        self.register(self.make_event("Inactive", hours=5, is_active=False))

        dispatched = tasks.dispatch_event_reminders()

        self.assertEqual(dispatched, 1)
        self.assertEqual([m.subject for m in mail.outbox], ["Reminder: Soon starts soon"])
        soon.refresh_from_db()
        self.assertIsNotNone(soon.reminder_sent_at)

    def test_reminders_are_sent_at_most_once(self):
        self.register(self.make_event("Soon", hours=5))

        tasks.dispatch_event_reminders()
        second_run = tasks.dispatch_event_reminders()

        self.assertEqual(second_run, 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_reminder_claim_prevents_duplicate_delivery(self):
        registration = self.register(self.make_event("Soon", hours=5))

        self.assertTrue(tasks.send_event_reminder(registration.pk))
        self.assertFalse(tasks.send_event_reminder(registration.pk))

        self.assertEqual(len(mail.outbox), 1)

    def test_failed_delivery_releases_the_claim_so_it_can_be_retried(self):
        registration = self.register(self.make_event("Soon", hours=5))

        with (
            mock.patch("bookings.tasks.send_mail", side_effect=OSError("smtp down")),
            self.assertRaises(Retry),
        ):
            tasks.send_event_reminder.apply(args=[registration.pk])

        registration.refresh_from_db()
        self.assertIsNone(registration.reminder_sent_at)
        self.assertTrue(tasks.send_event_reminder(registration.pk))

    @override_settings(REMINDER_WINDOW_HOURS=1)
    def test_window_is_configurable(self):
        self.register(self.make_event("Soon", hours=5))

        self.assertEqual(tasks.dispatch_event_reminders(), 0)
