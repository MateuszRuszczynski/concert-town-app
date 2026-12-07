from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.demo import DEMO_ORGANIZER_EMAIL
from events.models import Event

User = get_user_model()


class UpcomingFilterAndDemoUploadTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.demo_organizer = User.objects.create_user(
            email=DEMO_ORGANIZER_EMAIL, role=User.Role.ORGANIZER
        )
        self.upcoming = self.create_event("Upcoming", days=5)
        self.past = self.create_event("Past", days=-5)

    def create_event(self, title, days):
        return Event.objects.create(
            title=title,
            description="Description",
            location="online",
            starts_at=timezone.now() + timezone.timedelta(days=days),
            price="1.00",
            total_seats=10,
            available_seats=10,
            organizer=self.demo_organizer,
        )

    def titles(self, query=""):
        response = self.client.get(f"{reverse('event-list')}{query}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return {event["title"] for event in response.data["results"]}

    def image(self):
        buffer = BytesIO()
        Image.new("RGB", (4, 4)).save(buffer, "PNG")
        return SimpleUploadedFile("event.png", buffer.getvalue(), content_type="image/png")

    def test_upcoming_filter_splits_events_by_start_time(self):
        self.assertEqual(self.titles(), {"Upcoming", "Past"})
        self.assertEqual(self.titles("?upcoming=true"), {"Upcoming"})
        self.assertEqual(self.titles("?upcoming=false"), {"Past"})

    def test_demo_account_cannot_upload_files(self):
        self.client.force_authenticate(user=self.demo_organizer)
        url = reverse("event-detail", kwargs={"pk": self.upcoming.pk})

        response = self.client.patch(url, {"image": self.image()}, format="multipart")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.upcoming.refresh_from_db()
        self.assertFalse(self.upcoming.image)

    def test_demo_account_can_still_edit_without_files(self):
        self.client.force_authenticate(user=self.demo_organizer)
        url = reverse("event-detail", kwargs={"pk": self.upcoming.pk})

        response = self.client.patch(url, {"title": "Renamed"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
