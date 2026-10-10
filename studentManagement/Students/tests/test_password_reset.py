"""Tests for the public forgot-password / token reset flow."""

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from Students.models import User
from Students.utils import DEFAULT_PASSWORD

from .helpers import STUDENT_ID, LoggedInMixin, make_student

NEW_PASSWORD = "EduTrack#Reset2026"


class ForgotPasswordTests(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = make_student(STUDENT_ID, first_name="Sam")
        cls.url = reverse("forgot_password")

    def test_anonymous_can_open_the_form(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="user_id"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_login_page_links_to_forgot_password(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, reverse("forgot_password"))

    def test_valid_user_id_sends_email_and_does_not_leak_unknown_ids(self):
        response = self.client.post(self.url, {"user_id": STUDENT_ID})
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(STUDENT_ID, mail.outbox[0].body)

        mail.outbox.clear()
        response = self.client.post(self.url, {"user_id": "S9999999"})
        self.assertRedirects(response, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 0)

    def test_archived_account_does_not_receive_email(self):
        User.objects.filter(username=STUDENT_ID).update(is_archived=True)
        self.client.post(self.url, {"user_id": STUDENT_ID})
        self.assertEqual(len(mail.outbox), 0)


class ResetPasswordConfirmTests(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = make_student(STUDENT_ID)

    def _confirm_url(self, user=None):
        user = user or User.objects.get(username=STUDENT_ID)
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        return reverse("password_reset_confirm", kwargs={"uidb64": uid, "token": token})

    def test_invalid_token_shows_error(self):
        uid = urlsafe_base64_encode(force_bytes(self.student.user.pk))
        url = reverse("password_reset_confirm", kwargs={"uidb64": uid, "token": "wrong-token"})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "not valid")

    def test_valid_token_sets_new_password(self):
        response = self.client.get(self._confirm_url(), follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="new_password1"')
        self.assertContains(response, 'name="new_password2"')
        post_url = response.request["PATH_INFO"]
        response = self.client.post(
            post_url,
            {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        )
        self.assertRedirects(response, reverse("password_reset_complete"))
        user = User.objects.get(username=STUDENT_ID)
        self.assertTrue(user.check_password(NEW_PASSWORD))
        self.assertTrue(self.client.login(username=STUDENT_ID, password=NEW_PASSWORD))

    def test_cannot_set_the_default_password(self):
        response = self.client.get(self._confirm_url(), follow=True)
        post_url = response.request["PATH_INFO"]
        response = self.client.post(
            post_url,
            {"new_password1": DEFAULT_PASSWORD, "new_password2": DEFAULT_PASSWORD},
        )
        self.assertEqual(response.status_code, 200)
        self.assertTrue(User.objects.get(username=STUDENT_ID).check_password("EduTrack#Test2026"))
