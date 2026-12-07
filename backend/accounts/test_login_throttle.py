from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class LoginThrottleTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        User.objects.create_user(email="throttle@example.com", password="Password123!")

    def login(self, password="Password123!"):
        return self.client.post(
            reverse("token_obtain_pair"),
            {"email": "throttle@example.com", "password": password},
        )

    def test_anonymous_browsing_does_not_consume_the_login_limit(self):
        for _ in range(20):
            self.client.get(reverse("event-list"))

        self.assertEqual(self.login().status_code, status.HTTP_200_OK)

    def test_login_attempts_are_still_limited(self):
        responses = [self.login(password="wrong-password") for _ in range(21)]

        self.assertEqual(responses[19].status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(responses[20].status_code, status.HTTP_429_TOO_MANY_REQUESTS)
