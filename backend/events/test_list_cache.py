from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import override_settings
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework.test import APITestCase

from bookings import services
from events import cache as events_cache
from events.models import Category, Event

User = get_user_model()


@override_settings(EVENT_LIST_CACHE_TTL=60)
class EventListCacheTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.organizer = User.objects.create_user(
            email="cache-organizer@example.com", role=User.Role.ORGANIZER
        )
        self.attendee = User.objects.create_user(email="cache-attendee@example.com")
        self.event = self.make_event("First event")

    def make_event(self, title, **extra):
        return Event.objects.create(
            title=title,
            description="Description",
            starts_at=timezone.now() + timezone.timedelta(days=3),
            price="10.00",
            total_seats=5,
            available_seats=5,
            location="online",
            organizer=self.organizer,
            **extra,
        )

    def titles(self, response):
        return {item["title"] for item in response.data["results"]}

    def test_repeated_request_is_served_without_database_queries(self):
        self.client.get("/api/events/")

        with CaptureQueriesContext(connection) as queries:
            response = self.client.get("/api/events/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(queries), 0)
        self.assertEqual(self.titles(response), {"First event"})

    def test_creating_an_event_invalidates_the_cached_list(self):
        self.client.get("/api/events/")

        self.make_event("Second event")

        response = self.client.get("/api/events/")
        self.assertEqual(self.titles(response), {"First event", "Second event"})

    def test_deactivating_an_event_invalidates_the_cached_list(self):
        self.client.get("/api/events/")

        self.client.force_authenticate(self.organizer)
        deleted = self.client.delete(f"/api/events/{self.event.pk}/")
        self.client.force_authenticate(None)
        self.assertEqual(deleted.status_code, 204)

        response = self.client.get("/api/events/")
        self.assertEqual(self.titles(response), set())

    def test_registration_and_cancellation_refresh_available_seats(self):
        self.client.get("/api/events/")

        registration = services.register_user(self.event.pk, self.attendee)
        response = self.client.get("/api/events/")
        self.assertEqual(response.data["results"][0]["available_seats"], 4)

        services.cancel_registration(registration.pk, self.event.pk)
        response = self.client.get("/api/events/")
        self.assertEqual(response.data["results"][0]["available_seats"], 5)

    def test_category_rename_invalidates_the_cached_list(self):
        category = Category.objects.create(name="Jazz", slug="jazz")
        Event.objects.filter(pk=self.event.pk).update(category=category)
        events_cache.bump_version()
        self.client.get("/api/events/")

        category.name = "Smooth Jazz"
        category.save()

        response = self.client.get("/api/events/")
        self.assertEqual(response.data["results"][0]["category"]["name"], "Smooth Jazz")

    def test_different_query_strings_are_cached_separately(self):
        self.make_event("Another")

        everything = self.client.get("/api/events/")
        searched = self.client.get("/api/events/", {"search": "another"})

        self.assertEqual(self.titles(everything), {"First event", "Another"})
        self.assertEqual(self.titles(searched), {"Another"})

    def test_invalidation_is_repeated_after_commit(self):
        before = events_cache.current_version()

        with self.captureOnCommitCallbacks(execute=True):
            self.make_event("Committed event")

        self.assertGreaterEqual(events_cache.current_version(), before + 2)

    @override_settings(EVENT_LIST_CACHE_TTL=0)
    def test_cache_can_be_disabled(self):
        self.client.get("/api/events/")

        with CaptureQueriesContext(connection) as queries:
            self.client.get("/api/events/")

        self.assertGreater(len(queries), 0)
