"""Tests for FR11 archive / restore (no hard deletes)."""

from django.test import TestCase
from django.urls import reverse

from Students.models import Course, User
from Students.search import search_courses, search_students

from .helpers import (
    ADMIN_ID,
    LECTURER_ID,
    PASSWORD,
    STUDENT_ID,
    LoggedInMixin,
    make_admin,
    make_lecturer,
    make_student,
)

SECOND_ADMIN_ID = "20010009"


class ArchiveBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.student = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")
        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer
        )


class ArchiveAccessTests(ArchiveBase):
    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse("admin_archive"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_students_and_lecturers_are_forbidden(self):
        for user_id in (STUDENT_ID, LECTURER_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(reverse("admin_archive")).status_code, 403, user_id)

    def test_state_change_is_post_only(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_archive_user", args=[STUDENT_ID]))
        self.assertEqual(response.status_code, 405)
        self.assertFalse(User.objects.get(username=STUDENT_ID).is_archived)


class ArchiveToggleTests(ArchiveBase):
    def test_archive_hides_user_from_default_list_and_search(self):
        self.sign_in(ADMIN_ID)
        response = self.client.post(reverse("admin_archive_user", args=[STUDENT_ID]), {"archive": "1"})
        self.assertRedirects(response, reverse("admin_archive"))
        user = User.objects.get(username=STUDENT_ID)
        self.assertTrue(user.is_archived)
        self.assertIsNotNone(user.archived_at)
        self.assertTrue(User.objects.filter(username=STUDENT_ID).exists())

        listing = self.client.get(reverse("admin_user_list"))
        self.assertNotIn(STUDENT_ID, [row["user"].username for row in listing.context["rows"]])
        archived_list = self.client.get(reverse("admin_user_list"), {"status": "archived"})
        self.assertEqual([row["user"].username for row in archived_list.context["rows"]], [STUDENT_ID])

        hidden = search_students({}, self.admin.user)
        self.assertNotIn(STUDENT_ID, [row.student_number for row in hidden])
        shown = search_students({"archived": "only"}, self.admin.user)
        self.assertEqual([row.student_number for row in shown], [STUDENT_ID])

    def test_restore_puts_user_back_on_the_default_list(self):
        User.objects.filter(username=STUDENT_ID).update(is_archived=True)
        self.sign_in(ADMIN_ID)
        self.client.post(reverse("admin_archive_user", args=[STUDENT_ID]), {"archive": "0"})
        user = User.objects.get(username=STUDENT_ID)
        self.assertFalse(user.is_archived)
        listing = self.client.get(reverse("admin_user_list"))
        self.assertIn(STUDENT_ID, [row["user"].username for row in listing.context["rows"]])

    def test_archived_user_cannot_sign_in(self):
        User.objects.filter(username=STUDENT_ID).update(is_archived=True)
        response = self.client.post(reverse("login"), {"username": STUDENT_ID, "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "archived")
        self.assertFalse(response.context["user"].is_authenticated)

    def test_cannot_archive_last_active_admin(self):
        self.sign_in(ADMIN_ID)
        response = self.client.post(reverse("admin_archive_user", args=[ADMIN_ID]), {"archive": "1"})
        self.assertFalse(User.objects.get(username=ADMIN_ID).is_archived)
        self.assertEqual(response.status_code, 302)

    def test_second_admin_can_be_archived(self):
        make_admin(SECOND_ADMIN_ID)
        self.sign_in(ADMIN_ID)
        self.client.post(reverse("admin_archive_user", args=[SECOND_ADMIN_ID]), {"archive": "1"})
        self.assertTrue(User.objects.get(username=SECOND_ADMIN_ID).is_archived)

    def test_archive_hides_course_from_catalog_until_restored(self):
        self.sign_in(ADMIN_ID)
        self.client.post(reverse("admin_archive_course", args=["CMPG111"]), {"archive": "1"})
        course = Course.objects.get(pk="CMPG111")
        self.assertTrue(course.is_archived)
        catalog = self.client.get(reverse("course_list"))
        self.assertEqual(list(catalog.context["courses"]), [])
        self.assertContains(catalog, "No courses found.")
        self.assertFalse(search_courses({}, self.admin.user).filter(pk="CMPG111").exists())
        self.assertTrue(search_courses({"archived": "only"}, self.admin.user).filter(pk="CMPG111").exists())

        archive_page = self.client.get(reverse("admin_archive"), {"entity": "course", "archived": "only"})
        self.assertContains(archive_page, "CMPG111")
        self.assertContains(archive_page, 'name="csrfmiddlewaretoken"')

        self.client.post(reverse("admin_archive_course", args=["CMPG111"]), {"archive": "0"})
        self.assertFalse(Course.objects.get(pk="CMPG111").is_archived)
        catalog = self.client.get(reverse("course_list"))
        self.assertContains(catalog, "CMPG111")
