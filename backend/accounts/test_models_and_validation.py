from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APITestCase

from accounts.models import OrganizerRoleRequest

User = get_user_model()


class UserManagerTests(TestCase):
    def test_create_user_normalizes_email_and_defaults_to_customer(self):
        user = User.objects.create_user(email="Jan@EXAMPLE.com", password="S3cret-pass!")

        self.assertEqual(user.email, "Jan@example.com")
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(user.is_staff)
        self.assertTrue(user.check_password("S3cret-pass!"))

    def test_create_user_without_password_sets_unusable_password(self):
        user = User.objects.create_user(email="nopass@example.com")

        self.assertFalse(user.has_usable_password())

    def test_create_user_requires_email(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(email="", password="S3cret-pass!")

    def test_create_superuser_sets_admin_role_and_flags(self):
        admin = User.objects.create_superuser(email="root@example.com", password="S3cret-pass!")

        self.assertEqual(admin.role, User.Role.ADMIN)
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_create_superuser_rejects_non_staff_or_non_superuser_flags(self):
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="a@example.com", password="S3cret-pass!", is_staff=False
            )
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                email="b@example.com", password="S3cret-pass!", is_superuser=False
            )

    def test_string_representations(self):
        user = User.objects.create_user(email="jan@example.com", password="S3cret-pass!")
        role_request = OrganizerRoleRequest.objects.create(user=user)

        self.assertEqual(str(user), "jan@example.com")
        self.assertEqual(str(role_request), "jan@example.com - pending")


class LoginValidationTests(APITestCase):
    def test_login_requires_email(self):
        response = self.client.post("/api/auth/login/", {"password": "x"}, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json())

    def test_login_rejects_malformed_email(self):
        response = self.client.post(
            "/api/auth/login/", {"email": "not-an-email", "password": "x"}, format="json"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json())


class OrganizerRequestFilterTests(APITestCase):
    def test_invalid_status_filter_returns_400_for_admin(self):
        admin = User.objects.create_superuser(email="root@example.com", password="S3cret-pass!")
        self.client.force_authenticate(admin)

        response = self.client.get("/api/auth/organizer-requests/?status=bogus")

        self.assertEqual(response.status_code, 400)
        self.assertIn("status", response.json())
