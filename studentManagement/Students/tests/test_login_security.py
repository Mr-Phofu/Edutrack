"""Wrong-password wording, the 3-try lock, and the 30-minute session."""

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from Students.forms import DEACTIVATED_ACCOUNT_MESSAGE, INCORRECT_CREDENTIALS_MESSAGE
from Students.models import User

from .helpers import ADMIN_ID, PASSWORD, make_admin


class LoginMessageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)

    def post_login(self, username, password):
        return self.client.post(reverse("login"), {"username": username, "password": password})

    def test_unknown_user_and_bad_password_use_the_same_sentence(self):
        missing = self.post_login("S0000000", PASSWORD)
        wrong = self.post_login(ADMIN_ID, "WrongPass1!")
        malformed = self.post_login("not-an-id", "WrongPass1!")
        for response in (missing, wrong, malformed):
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, INCORRECT_CREDENTIALS_MESSAGE)
            self.assertNotContains(response, DEACTIVATED_ACCOUNT_MESSAGE)
        self.assertTrue(User.objects.get(username=ADMIN_ID).is_active)

    def test_three_failures_lock_the_account(self):
        for _ in range(2):
            response = self.post_login(ADMIN_ID, "WrongPass1!")
            self.assertContains(response, INCORRECT_CREDENTIALS_MESSAGE)
        third = self.post_login(ADMIN_ID, "WrongPass1!")
        self.assertContains(third, DEACTIVATED_ACCOUNT_MESSAGE)
        self.assertNotContains(third, INCORRECT_CREDENTIALS_MESSAGE)
        self.assertFalse(User.objects.get(username=ADMIN_ID).is_active)

        fourth = self.post_login(ADMIN_ID, PASSWORD)
        self.assertContains(fourth, DEACTIVATED_ACCOUNT_MESSAGE)
        self.assertFalse(fourth.context["user"].is_authenticated)

    def test_a_deactivated_account_uses_the_srs_sentence(self):
        User.objects.filter(username=ADMIN_ID).update(is_active=False)
        response = self.post_login(ADMIN_ID, PASSWORD)
        self.assertContains(response, DEACTIVATED_ACCOUNT_MESSAGE)
        self.assertNotContains(response, INCORRECT_CREDENTIALS_MESSAGE)

    def test_success_clears_the_failure_counter(self):
        self.post_login(ADMIN_ID, "WrongPass1!")
        self.assertEqual(User.objects.get(username=ADMIN_ID).failed_login_attempts, 1)
        self.post_login(ADMIN_ID, PASSWORD)
        self.assertEqual(User.objects.get(username=ADMIN_ID).failed_login_attempts, 0)
        self.assertTrue(User.objects.get(username=ADMIN_ID).is_active)


class SessionExpiryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        make_admin(ADMIN_ID)

    def test_session_settings_are_thirty_minutes(self):
        self.assertEqual(settings.SESSION_COOKIE_AGE, 1800)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertTrue(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE)

    def test_an_expired_session_goes_to_login(self):
        self.assertTrue(self.client.login(username=ADMIN_ID, password=PASSWORD))
        session = self.client.session
        session.set_expiry(-5)
        session.save()
        response = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))
