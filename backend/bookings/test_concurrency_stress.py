from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.http import Http404
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from bookings import services
from bookings.models import EventRegistration
from bookings.testing import ConcurrentActionsMixin
from events.models import Event

User = get_user_model()


class BookingStressTests(ConcurrentActionsMixin, TransactionTestCase):
    SEATS = 5
    CONTENDERS = 20

    def setUp(self):
        cache.clear()
        self.organizer = User.objects.create_user(
            email="stress-organizer@example.com", role=User.Role.ORGANIZER
        )
        self.users = [
            User.objects.create_user(email=f"stress-{index}@example.com")
            for index in range(self.CONTENDERS)
        ]
        self.event = Event.objects.create(
            title="Stress event",
            description="Description",
            location="online",
            starts_at=timezone.now() + timezone.timedelta(days=10),
            price="10.00",
            total_seats=self.SEATS,
            available_seats=self.SEATS,
            organizer=self.organizer,
        )

    def register_via_api(self, user):
        client = APIClient()
        client.force_authenticate(user=user)
        return client.post(reverse("registration-create"), {"event_id": self.event.pk}).status_code

    def assert_counter_matches_registrations(self):
        self.event.refresh_from_db()
        registered = self.event.registrations.count()
        self.assertGreaterEqual(self.event.available_seats, 0)
        self.assertLessEqual(registered, self.event.total_seats)
        self.assertEqual(self.event.available_seats, self.event.total_seats - registered)

    def test_many_users_racing_for_few_seats_never_oversell(self):
        responses = self.run_concurrently(
            *[lambda user=user: self.register_via_api(user) for user in self.users]
        )

        self.assertEqual(responses.count(201), self.SEATS)
        self.assertEqual(responses.count(409), self.CONTENDERS - self.SEATS)
        self.assert_counter_matches_registrations()
        self.assertEqual(self.event.available_seats, 0)

    def test_double_submit_by_the_same_user_creates_one_registration(self):
        user = self.users[0]

        responses = self.run_concurrently(
            lambda: self.register_via_api(user), lambda: self.register_via_api(user)
        )

        self.assertCountEqual(responses, [201, 409])
        self.assertEqual(EventRegistration.objects.filter(event=self.event, user=user).count(), 1)
        self.assert_counter_matches_registrations()
        self.assertEqual(self.event.available_seats, self.SEATS - 1)

    def test_cancellation_and_registration_for_the_last_seat_stay_consistent(self):
        Event.objects.filter(pk=self.event.pk).update(total_seats=1, available_seats=1)
        holder, newcomer = self.users[0], self.users[1]
        registration = services.register_user(self.event.pk, holder)

        def cancel():
            try:
                services.cancel_registration(registration.pk, self.event.pk)
                return "canceled"
            except Http404:
                return "missing"

        results = self.run_concurrently(cancel, lambda: self.register_via_api(newcomer))

        self.assertEqual(results[0], "canceled")
        self.assertIn(results[1], (201, 409))
        self.assert_counter_matches_registrations()
        self.assertEqual(self.event.registrations.count(), int(results[1] == 201))

    def test_mixed_registrations_and_cancellations_keep_the_invariant(self):
        early = [services.register_user(self.event.pk, user) for user in self.users[:3]]
        cancels = [
            lambda registration=registration: services.cancel_registration(
                registration.pk, self.event.pk
            )
            for registration in early
        ]
        registers = [lambda user=user: self.register_via_api(user) for user in self.users[3:13]]

        self.run_concurrently(*cancels, *registers)

        self.assert_counter_matches_registrations()
        self.assertGreaterEqual(self.event.registrations.count(), 2)
        self.assertLessEqual(self.event.registrations.count(), self.SEATS)
