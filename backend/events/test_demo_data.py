from io import StringIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from accounts.demo import DEMO_CUSTOMER_EMAIL, DEMO_ORGANIZER_EMAIL
from events.models import Event
from events.tasks import refresh_demo_data

User = get_user_model()


@override_settings(DEMO_PASSWORD="")
class DemoDataTests(APITestCase):
    def setUp(self):
        cache.clear()

    def seed(self):
        call_command("seed_data", stdout=StringIO())

    def login(self, email):
        return self.client.post(
            reverse("token_obtain_pair"), {"email": email, "password": "demo-pass-123"}
        )

    def test_seed_never_touches_a_publicly_registered_admin_address(self):
        squatter = User.objects.create_user(email="admin@example.com", password="Password123!")

        self.seed()

        squatter.refresh_from_db()
        self.assertFalse(squatter.is_superuser)
        self.assertFalse(squatter.is_staff)
        self.assertEqual(squatter.role, User.Role.CUSTOMER)

    def test_demo_accounts_cannot_log_in_without_a_configured_password(self):
        self.seed()

        for email in (DEMO_ORGANIZER_EMAIL, DEMO_CUSTOMER_EMAIL):
            self.assertFalse(User.objects.get(email=email).has_usable_password())

    @override_settings(DEMO_PASSWORD="demo-pass-123")
    def test_configured_password_lets_both_demo_accounts_log_in(self):
        self.seed()

        self.assertEqual(self.login(DEMO_ORGANIZER_EMAIL).status_code, 200)
        self.assertEqual(self.login(DEMO_CUSTOMER_EMAIL).status_code, 200)

    def test_demo_customer_has_registrations_with_matching_seat_counters(self):
        self.seed()
        self.seed()

        events = Event.objects.filter(registrations__user__email=DEMO_CUSTOMER_EMAIL)
        self.assertEqual(events.count(), 2)
        for event in events:
            self.assertEqual(event.available_seats, event.total_seats - 1)

    def test_rerun_keeps_upcoming_dates_and_moves_started_events_forward(self):
        self.seed()
        upcoming = Event.objects.get(title="Odesa Jazz Night")
        planned = timezone.now() + timezone.timedelta(days=3)
        Event.objects.filter(pk=upcoming.pk).update(
            starts_at=planned, ends_at=planned + timezone.timedelta(hours=2)
        )
        started = Event.objects.get(title="Frontend Summit")
        Event.objects.filter(pk=started.pk).update(
            starts_at=timezone.now() - timezone.timedelta(days=1)
        )

        self.seed()

        upcoming.refresh_from_db()
        started.refresh_from_db()
        self.assertEqual(upcoming.starts_at, planned)
        self.assertGreater(started.starts_at, timezone.now())

    def test_rerun_hides_events_added_through_the_demo_organizer(self):
        self.seed()
        organizer = User.objects.get(email=DEMO_ORGANIZER_EMAIL)
        extra = Event.objects.create(
            title="Added by a visitor",
            description="Description",
            location="online",
            starts_at=timezone.now() + timezone.timedelta(days=3),
            price="1.00",
            total_seats=5,
            available_seats=5,
            organizer=organizer,
        )

        self.seed()

        extra.refresh_from_db()
        self.assertFalse(extra.is_active)

    def test_scheduled_refresh_does_nothing_without_a_demo_password(self):
        self.assertFalse(refresh_demo_data())
        self.assertEqual(Event.objects.count(), 0)

    @override_settings(DEMO_PASSWORD="demo-pass-123")
    def test_scheduled_refresh_seeds_when_demo_is_enabled(self):
        self.assertTrue(refresh_demo_data())
        self.assertEqual(Event.objects.count(), 11)
