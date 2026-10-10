"""Tests for the forced password change page and the middleware that sends people to it."""

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from Students.models import User

from .helpers import (
    ADMIN_ID,
    DEFAULT_PASSWORD,
    LECTURER_ID,
    PASSWORD,
    STUDENT_ID,
    LoggedInMixin,
    make_admin,
    make_lecturer,
    make_student,
)

NEW_PASSWORD = "Brand-New-Pass#77"


class ForcedPasswordChangeBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        # Brand new accounts: they still have the default password
        cls.new_student = make_student(STUDENT_ID, password=DEFAULT_PASSWORD)
        cls.new_lecturer = make_lecturer(LECTURER_ID, password=DEFAULT_PASSWORD)
        cls.new_admin = make_admin(ADMIN_ID, password=DEFAULT_PASSWORD)
        # An established account with its own password
        cls.settled = make_student("S2104939", password=PASSWORD)
        cls.force_url = reverse("force_password_change")

    def assertForced(self, response):
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.force_url)


class MiddlewareRedirectTests(ForcedPasswordChangeBase):
    def test_default_password_is_redirected_from_every_dashboard(self):
        pages = {
            STUDENT_ID: ["student_dashboard", "student_grades", "student_transcript", "student_module_registration"],
            LECTURER_ID: ["lecturer_roster", "lecturer_mark_entry"],
            ADMIN_ID: ["admin_dashboard", "course_list", "admin_create_user"],
        }
        for user_id, names in pages.items():
            self.sign_in(user_id, DEFAULT_PASSWORD)
            for name in names:
                with self.subTest(user=user_id, page=name):
                    self.assertForced(self.client.get(reverse(name)))

    def test_dashboard_redirect_and_home_are_also_redirected(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        self.assertForced(self.client.get(reverse("dashboard_redirect")))
        self.assertForced(self.client.get(reverse("home")))
        self.assertForced(self.client.get("/"))

    def test_post_requests_are_redirected_too(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        self.assertForced(self.client.post(reverse("student_module_registration"), {"action": "enroll"}))

    def test_signing_in_with_the_default_password_lands_on_the_reset_page(self):
        response = self.client.post(reverse("login"), {"username": STUDENT_ID, "password": DEFAULT_PASSWORD}, follow=True)
        self.assertEqual(response.redirect_chain[-1][0], self.force_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Choose a new password")

    def test_each_redirect_explains_why(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.client.get(reverse("student_dashboard"), follow=True)
        messages = [str(message) for message in response.context["messages"]]
        self.assertTrue(any("default password" in text for text in messages))

    def test_users_with_their_own_password_are_not_redirected(self):
        self.sign_in("S2104939", PASSWORD)
        self.assertEqual(self.client.get(reverse("student_dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("student_grades")).status_code, 200)

    def test_anonymous_users_are_not_touched_by_the_middleware(self):
        response = self.client.get(reverse("student_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)

    # -- exemptions --

    def test_reset_page_itself_is_not_redirected(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.client.get(self.force_url)
        self.assertEqual(response.status_code, 200)

    def test_logout_is_exempt(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        # Signed out for real: protected pages now go to the normal login page
        self.assertTrue(self.client.get(reverse("student_dashboard")).url.startswith(reverse("login")))

    def test_static_and_media_paths_are_exempt(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.client.get("/" + settings.STATIC_URL.lstrip("/") + "css/custom-theme.css")
        self.assertNotEqual(response.get("Location"), self.force_url)
        response = self.client.get("/static/does-not-exist.txt")
        self.assertNotEqual(response.get("Location"), self.force_url)

    def test_django_admin_login_is_exempt(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.client.get(reverse("admin:login"))
        self.assertNotEqual(response.get("Location"), self.force_url)

    def test_other_django_admin_pages_are_not_exempt(self):
        self.sign_in(ADMIN_ID, DEFAULT_PASSWORD)
        self.assertForced(self.client.get(reverse("admin:index")))


class ForcePasswordChangeViewTests(ForcedPasswordChangeBase):
    def change(self, new1=NEW_PASSWORD, new2=None, **kwargs):
        return self.client.post(
            self.force_url,
            {"new_password1": new1, "new_password2": new1 if new2 is None else new2},
            **kwargs,
        )

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(self.force_url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))
        self.assertEqual(self.client.post(self.force_url, {}).status_code, 302)

    def test_page_renders_a_form_with_csrf_token(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.client.get(self.force_url)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'name="new_password1"')
        self.assertContains(response, 'name="new_password2"')

    def test_works_for_every_role(self):
        for user_id in (STUDENT_ID, LECTURER_ID, ADMIN_ID):
            with self.subTest(user=user_id):
                self.sign_in(user_id, DEFAULT_PASSWORD)
                response = self.change()
                self.assertRedirects(response, reverse("dashboard_redirect"), fetch_redirect_response=False)
                self.assertTrue(User.objects.get(username=user_id).check_password(NEW_PASSWORD))

    def test_successful_change_keeps_the_session_alive(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        self.change()
        # No new login is needed, and the dashboard is no longer redirected
        response = self.client.get(reverse("student_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.wsgi_request.user.username, STUDENT_ID)

    def test_old_default_password_stops_working_and_new_one_works(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        self.change()
        self.client.logout()
        self.assertFalse(self.client.login(username=STUDENT_ID, password=DEFAULT_PASSWORD))
        self.assertTrue(self.client.login(username=STUDENT_ID, password=NEW_PASSWORD))
        self.assertEqual(self.client.get(reverse("student_dashboard")).status_code, 200)

    def test_full_flow_through_the_login_page(self):
        response = self.client.post(reverse("login"), {"username": LECTURER_ID, "password": DEFAULT_PASSWORD}, follow=True)
        self.assertEqual(response.redirect_chain[-1][0], self.force_url)
        response = self.change(follow=True)
        self.assertEqual(response.redirect_chain[-1][0], reverse("lecturer_roster"))
        self.assertEqual(response.status_code, 200)

    def test_new_password_must_differ_from_the_default(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.change(DEFAULT_PASSWORD)
        self.assertEqual(response.status_code, 200)
        self.assertIn("new_password1", response.context["form"].errors)
        self.assertTrue(User.objects.get(username=STUDENT_ID).check_password(DEFAULT_PASSWORD))

    def test_passwords_must_match(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.change(NEW_PASSWORD, "Something-Else#88")
        self.assertEqual(response.status_code, 200)
        self.assertIn("new_password2", response.context["form"].errors)
        self.assertTrue(User.objects.get(username=STUDENT_ID).check_password(DEFAULT_PASSWORD))

    def test_django_password_validators_are_applied(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        weak = {
            "short": "Ab1!",
            "common": "password",
            "numeric": "83947261095",
            "like the user id": STUDENT_ID,
        }
        for label, password in weak.items():
            with self.subTest(label):
                response = self.change(password)
                self.assertEqual(response.status_code, 200)
                self.assertIn("new_password1", response.context["form"].errors)
        self.assertTrue(User.objects.get(username=STUDENT_ID).check_password(DEFAULT_PASSWORD))

    def test_blank_fields_are_rejected(self):
        self.sign_in(STUDENT_ID, DEFAULT_PASSWORD)
        response = self.client.post(self.force_url, {"new_password1": "", "new_password2": ""})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)

    def test_page_is_not_a_back_door_for_people_with_their_own_password(self):
        self.sign_in("S2104939", PASSWORD)
        self.assertRedirects(self.client.get(self.force_url), reverse("dashboard_redirect"), fetch_redirect_response=False)
        response = self.client.post(
            self.force_url, {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD}
        )
        self.assertRedirects(response, reverse("dashboard_redirect"), fetch_redirect_response=False)
        self.assertTrue(User.objects.get(username="S2104939").check_password(PASSWORD))


class AdminCreatedAccountFlowTests(LoggedInMixin, TestCase):
    def test_account_created_without_a_password_must_reset_on_first_login(self):
        make_admin(ADMIN_ID)
        self.sign_in(ADMIN_ID)
        self.client.post(
            reverse("admin_create_user"),
            {"role": "student", "user_id": "S2104777", "first_name": "New", "last_name": "Student", "password": ""},
        )
        self.client.logout()

        response = self.client.post(reverse("login"), {"username": "S2104777", "password": DEFAULT_PASSWORD}, follow=True)
        self.assertEqual(response.redirect_chain[-1][0], reverse("force_password_change"))

        self.client.post(
            reverse("force_password_change"), {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD}
        )
        self.assertEqual(self.client.get(reverse("student_dashboard")).status_code, 200)

    def test_account_created_with_a_typed_password_is_not_forced(self):
        make_admin(ADMIN_ID)
        self.sign_in(ADMIN_ID)
        self.client.post(
            reverse("admin_create_user"),
            {"role": "student", "user_id": "S2104778", "password": "Str0ng-Pass-99"},
        )
        self.client.logout()
        self.assertTrue(self.client.login(username="S2104778", password="Str0ng-Pass-99"))
        self.assertEqual(self.client.get(reverse("student_dashboard")).status_code, 200)
