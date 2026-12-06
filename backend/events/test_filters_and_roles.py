from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from events.models import Category, Event

User = get_user_model()


class RoleConstraintTests(TestCase):
    def test_database_rejects_unknown_role(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email="bad-role@example.com", role="boss")

    def test_database_rejects_role_with_different_casing(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(email="casing@example.com", role="Organizer")


class EventListFilterTests(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user(
            email="filters-organizer@example.com", role=User.Role.ORGANIZER
        )
        self.jazz = Category.objects.create(name="Jazz", slug="jazz")
        self.rock = Category.objects.create(name="Rock", slug="rock")
        self.jazz_event = self.make_event("Blue Note Night", self.jazz)
        self.rock_event = self.make_event("Loud Garage Show", self.rock)

    def make_event(self, title, category):
        return Event.objects.create(
            title=title,
            description=f"{title} description",
            starts_at=timezone.now() + timezone.timedelta(days=3),
            price="10.00",
            total_seats=5,
            available_seats=5,
            location="online",
            organizer=self.organizer,
            category=category,
        )

    def titles(self, response):
        return {item["title"] for item in response.data["results"]}

    def test_search_matches_title_with_comma_separated_terms(self):
        response = self.client.get("/api/events/", {"search": "blue,note"})

        self.assertEqual(self.titles(response), {"Blue Note Night"})

    def test_filter_by_category_slug(self):
        response = self.client.get("/api/events/", {"category": "rock"})

        self.assertEqual(self.titles(response), {"Loud Garage Show"})

    def test_filter_by_organizer_id(self):
        other = User.objects.create_user(
            email="filters-other@example.com", role=User.Role.ORGANIZER
        )
        Event.objects.filter(pk=self.rock_event.pk).update(organizer=other)

        response = self.client.get("/api/events/", {"organizer": other.pk})

        self.assertEqual(self.titles(response), {"Loud Garage Show"})

    def test_my_events_supports_search(self):
        self.client.force_authenticate(self.organizer)

        response = self.client.get("/api/events/my/", {"search": "garage"})

        self.assertEqual(self.titles(response), {"Loud Garage Show"})
