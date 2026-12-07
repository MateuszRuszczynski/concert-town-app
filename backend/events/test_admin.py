from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import EventRegistration
from events.models import Event

User = get_user_model()


class EventAdminSeatTests(TransactionTestCase):
    def setUp(self):
        cache.clear()
        self.admin_user = User.objects.create_superuser("admin-seats@example.com", "Password123!")
        self.organizer = User.objects.create_user(
            email="admin-organizer@example.com", role=User.Role.ORGANIZER
        )
        self.starts_at = (timezone.now() + timezone.timedelta(days=5)).replace(microsecond=0)
        self.event = Event.objects.create(
            title="Admin event",
            description="Description",
            location="online",
            starts_at=self.starts_at,
            price="1.00",
            total_seats=2,
            available_seats=0,
            organizer=self.organizer,
        )
        for index in range(2):
            user = User.objects.create_user(email=f"admin-attendee-{index}@example.com")
            EventRegistration.objects.create(event=self.event, user=user)
        self.client.force_login(self.admin_user)

    def form_data(self, **overrides):
        data = {
            "title": "Admin event",
            "description": "Description",
            "starts_at_0": self.starts_at.strftime("%Y-%m-%d"),
            "starts_at_1": self.starts_at.strftime("%H:%M:%S"),
            "location": '"online"',
            "price": "1.00",
            "total_seats": 2,
            "organizer": self.organizer.pk,
            "is_active": "on",
        }
        data.update(overrides)
        return data

    def change(self, **overrides):
        url = reverse("admin:events_event_change", args=[self.event.pk])
        response = self.client.post(url, self.form_data(**overrides))
        self.event.refresh_from_db()
        return response

    def test_raising_capacity_recalculates_available_seats(self):
        response = self.change(total_seats=5)

        self.assertEqual(response.status_code, 302)
        self.assertEqual((self.event.total_seats, self.event.available_seats), (5, 3))

    def test_available_seats_cannot_be_overridden(self):
        self.change(available_seats=2)

        self.assertEqual(self.event.available_seats, 0)

    def test_capacity_below_registrations_is_rejected(self):
        response = self.change(total_seats=1)

        self.assertContains(response, "Capacity cannot be less than the number of registrations.")
        self.assertEqual((self.event.total_seats, self.event.available_seats), (2, 0))

    def test_new_event_starts_with_all_seats_available(self):
        response = self.client.post(
            reverse("admin:events_event_add"),
            self.form_data(title="Created in admin", total_seats=7),
        )

        self.assertEqual(response.status_code, 302)
        created = Event.objects.get(title="Created in admin")
        self.assertEqual((created.total_seats, created.available_seats), (7, 7))
