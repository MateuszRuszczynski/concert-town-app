from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from bookings import services
from bookings.models import EventRegistration
from events.models import Event

User = get_user_model()


class SeatConsistencyTests(TestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            email="seats-organizer@example.com", role=User.Role.ORGANIZER
        )
        self.event = Event.objects.create(
            title="Concert",
            description="Description",
            starts_at=timezone.now() + timezone.timedelta(days=5),
            price="10.00",
            total_seats=3,
            available_seats=3,
            location="online",
            organizer=self.organizer,
        )
        self.users = [User.objects.create_user(email=f"seats-{i}@example.com") for i in range(3)]

    def assert_counter_matches_registrations(self):
        self.event.refresh_from_db()
        self.assertEqual(
            self.event.available_seats,
            self.event.total_seats - self.event.registrations.count(),
        )

    def test_register_and_cancel_keep_counter_in_sync(self):
        registrations = [services.register_user(self.event.pk, user) for user in self.users[:2]]
        self.assert_counter_matches_registrations()
        self.assertEqual(self.event.available_seats, 1)

        services.cancel_registration(registrations[0].pk, self.event.pk)

        self.assert_counter_matches_registrations()
        self.assertEqual(self.event.available_seats, 2)

    def test_deleting_a_user_releases_their_seat(self):
        services.register_user(self.event.pk, self.users[0])
        services.register_user(self.event.pk, self.users[1])

        self.users[0].delete()

        self.assert_counter_matches_registrations()
        self.assertEqual(self.event.available_seats, 2)

    def test_bulk_deleting_registrations_releases_all_seats(self):
        for user in self.users:
            services.register_user(self.event.pk, user)
        self.event.refresh_from_db()
        self.assertEqual(self.event.available_seats, 0)

        EventRegistration.objects.filter(event=self.event).delete()

        self.assert_counter_matches_registrations()
        self.assertEqual(self.event.available_seats, 3)
