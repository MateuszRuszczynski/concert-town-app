from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from accounts.demo import DEMO_CUSTOMER_EMAIL, DEMO_ORGANIZER_EMAIL, HIDDEN_PARTICIPANT
from bookings import tasks
from bookings.models import EventRegistration
from events.models import Event

User = get_user_model()


class DemoAccountTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.organizer = User.objects.create_user(
            email=DEMO_ORGANIZER_EMAIL, role=User.Role.ORGANIZER
        )
        self.demo_customer = User.objects.create_user(email=DEMO_CUSTOMER_EMAIL)
        self.visitor = User.objects.create_user(
            email="visitor@example.com", first_name="Real", last_name="Person"
        )
        self.event = Event.objects.create(
            title="Demo event",
            description="Description",
            location="online",
            starts_at=timezone.now() + timezone.timedelta(hours=2),
            price="1.00",
            total_seats=10,
            available_seats=8,
            organizer=self.organizer,
        )
        self.demo_registration = EventRegistration.objects.create(
            event=self.event, user=self.demo_customer
        )
        self.visitor_registration = EventRegistration.objects.create(
            event=self.event, user=self.visitor
        )

    def participants(self, viewer):
        self.client.force_authenticate(user=viewer)
        url = reverse("registration-participants", kwargs={"event_id": self.event.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return {item["user"]["id"]: item["user"] for item in response.data["results"]}

    def test_public_registration_cannot_claim_a_demo_address(self):
        response = self.client.post(
            reverse("register"),
            {
                "email": "Intruder@Demo.Concert-Town.local",
                "password": "Password123!",
                "password_confirm": "Password123!",
            },
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_demo_organizer_cannot_see_visitor_personal_data(self):
        participants = self.participants(self.organizer)

        hidden = participants[self.visitor.pk]
        self.assertEqual(hidden, {"id": self.visitor.pk, **HIDDEN_PARTICIPANT})
        self.assertEqual(participants[self.demo_customer.pk]["email"], DEMO_CUSTOMER_EMAIL)

    def test_admin_still_sees_real_participant_data(self):
        admin = User.objects.create_user(email="demo-admin@example.com", role=User.Role.ADMIN)

        participants = self.participants(admin)

        self.assertEqual(participants[self.visitor.pk]["email"], "visitor@example.com")

    def test_no_email_is_sent_to_demo_addresses(self):
        self.assertFalse(tasks.send_registration_confirmation(self.demo_registration.pk))
        self.assertEqual(tasks.dispatch_event_reminders(), 1)

        self.assertEqual([message.to for message in mail.outbox], [["visitor@example.com"]])
