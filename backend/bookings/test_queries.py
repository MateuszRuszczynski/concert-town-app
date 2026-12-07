from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from bookings.models import EventRegistration
from events.models import Category, Event

User = get_user_model()


class RegistrationListQueryTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            email="queries-organizer@example.com", role=User.Role.ORGANIZER
        )
        self.attendee = User.objects.create_user(email="queries-attendee@example.com")
        self.created = 0

    def create_event(self):
        self.created += 1
        category = Category.objects.create(
            name=f"Category {self.created}", slug=f"category-{self.created}"
        )
        return Event.objects.create(
            title=f"Event {self.created}",
            description="Description",
            location="online",
            starts_at=timezone.now() + timezone.timedelta(days=5),
            price="1.00",
            total_seats=10,
            available_seats=10,
            organizer=self.organizer,
            category=category,
        )

    def count_queries(self, url):
        with CaptureQueriesContext(connection) as context:
            response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return len(context)

    def test_my_registrations_query_count_does_not_grow_with_results(self):
        self.client.force_authenticate(user=self.attendee)
        url = reverse("registration-list")
        EventRegistration.objects.create(event=self.create_event(), user=self.attendee)
        single = self.count_queries(url)

        for _ in range(4):
            EventRegistration.objects.create(event=self.create_event(), user=self.attendee)

        self.assertEqual(self.count_queries(url), single)

    def test_participant_list_query_count_does_not_grow_with_results(self):
        self.client.force_authenticate(user=self.organizer)
        event = self.create_event()
        url = reverse("registration-participants", kwargs={"event_id": event.pk})
        EventRegistration.objects.create(event=event, user=self.attendee)
        single = self.count_queries(url)

        for index in range(4):
            user = User.objects.create_user(email=f"queries-{index}@example.com")
            EventRegistration.objects.create(event=event, user=user)

        self.assertEqual(self.count_queries(url), single)
