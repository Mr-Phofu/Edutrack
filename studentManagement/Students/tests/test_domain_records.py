"""Tests for admin student/course edits and the student profile page (FR06 / FR07)."""

from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse

from Students.forms import EditCourseForm, EditStudentForm
from Students.models import Course, Enrollment, Student

from .helpers import (
    ADMIN_ID,
    LECTURER_ID,
    OTHER_STUDENT_ID,
    STUDENT_ID,
    LoggedInMixin,
    make_admin,
    make_lecturer,
    make_student,
)


class DomainRecordBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.student = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")
        cls.other = make_student(OTHER_STUDENT_ID, first_name="Bongani", last_name="Nkosi")
        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer, max_capacity=40
        )
        Enrollment.objects.create(student=cls.student, course=cls.course)
        Enrollment.objects.create(student=cls.other, course=cls.course)


class AccessTests(DomainRecordBase):
    def urls(self):
        return [
            reverse("admin_edit_student", args=[STUDENT_ID]),
            reverse("admin_edit_course", args=["CMPG111"]),
        ]

    def test_anonymous_is_sent_to_login(self):
        for url in self.urls() + [reverse("student_profile")]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response.url.startswith(reverse("login")), url)

    def test_wrong_roles_are_forbidden(self):
        self.sign_in(STUDENT_ID)
        for url in self.urls():
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.sign_in(LECTURER_ID)
        for url in self.urls() + [reverse("student_profile")]:
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_admin_cannot_open_student_profile(self):
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.get(reverse("student_profile")).status_code, 403)


class AdminEditStudentTests(DomainRecordBase):
    def url(self):
        return reverse("admin_edit_student", args=[STUDENT_ID])

    def test_admin_can_update_profile_fields(self):
        self.sign_in(ADMIN_ID)
        response = self.client.post(
            self.url(),
            {
                "first_name": "Thandi",
                "last_name": "Updated",
                "email": "thandi@edutrack.ac.za",
                "date_of_birth": "2004-05-12",
                "enrollment_status": Student.STATUS_SUSPENDED,
            },
        )
        self.assertRedirects(response, reverse("admin_user_list"), fetch_redirect_response=False)
        self.student.refresh_from_db()
        self.student.user.refresh_from_db()
        self.assertEqual(self.student.user.last_name, "Updated")
        self.assertEqual(self.student.user.email, "thandi@edutrack.ac.za")
        self.assertEqual(self.student.date_of_birth, date(2004, 5, 12))
        self.assertEqual(self.student.enrollment_status, Student.STATUS_SUSPENDED)

    def test_future_date_of_birth_is_rejected(self):
        form = EditStudentForm(
            {
                "first_name": "Thandi",
                "last_name": "Mokoena",
                "enrollment_status": "active",
                "date_of_birth": (date.today() + timedelta(days=2)).isoformat(),
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("date_of_birth", form.errors)

    def test_missing_email_gets_the_campus_default(self):
        self.sign_in(ADMIN_ID)
        self.client.post(
            self.url(),
            {"first_name": "Thandi", "last_name": "Mokoena", "email": "", "enrollment_status": "active"},
        )
        self.student.user.refresh_from_db()
        self.assertEqual(self.student.user.email, f"{STUDENT_ID}@edutrack.ac.za")

    def test_unknown_student_is_404(self):
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.get(reverse("admin_edit_student", args=["S9999999"])).status_code, 404)


class AdminEditCourseTests(DomainRecordBase):
    def url(self):
        return reverse("admin_edit_course", args=["CMPG111"])

    def test_admin_can_edit_name_credits_lecturer(self):
        self.sign_in(ADMIN_ID)
        response = self.client.post(
            self.url(),
            {
                "course_name": "Web Development",
                "credits": "16",
                "max_capacity": "40",
                "lecture": LECTURER_ID,
            },
        )
        self.assertRedirects(response, reverse("course_list"), fetch_redirect_response=False)
        self.course.refresh_from_db()
        self.assertEqual(self.course.course_name, "Web Development")
        self.assertEqual(self.course.credits, 16)

    def test_capacity_cannot_fall_below_enrolment(self):
        self.sign_in(ADMIN_ID)
        form = EditCourseForm(
            {"course_name": "Web Dev", "credits": "12", "max_capacity": "1", "lecture": LECTURER_ID},
            instance=self.course,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("max_capacity", form.errors)
        response = self.client.post(
            self.url(),
            {"course_name": "Web Dev", "credits": "12", "max_capacity": "1", "lecture": LECTURER_ID},
        )
        self.assertEqual(response.status_code, 200)
        self.course.refresh_from_db()
        self.assertEqual(self.course.max_capacity, 40)

    def test_capacity_equal_to_enrolment_is_allowed(self):
        self.sign_in(ADMIN_ID)
        self.client.post(
            self.url(),
            {"course_name": "Web Dev", "credits": "12", "max_capacity": "2", "lecture": LECTURER_ID},
        )
        self.course.refresh_from_db()
        self.assertEqual(self.course.max_capacity, 2)

    def test_page_has_csrf_and_readonly_code(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url())
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'value="CMPG111"')
        self.assertContains(response, "readonly")


class StudentProfileTests(DomainRecordBase):
    def test_student_sees_own_profile_and_can_update_contact(self):
        self.sign_in(STUDENT_ID)
        response = self.client.get(reverse("student_profile"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, STUDENT_ID)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, "readonly")

        response = self.client.post(
            reverse("student_profile"),
            {"email": "thandi.m@edutrack.ac.za"},
        )
        self.assertRedirects(response, reverse("student_profile"), fetch_redirect_response=False)
        self.student.user.refresh_from_db()
        self.assertEqual(self.student.user.email, "thandi.m@edutrack.ac.za")

    def test_student_cannot_change_enrolment_status_from_the_profile(self):
        self.sign_in(STUDENT_ID)
        self.client.post(
            reverse("student_profile"),
            {"email": "x@edutrack.ac.za", "enrollment_status": Student.STATUS_GRADUATED},
        )
        self.student.refresh_from_db()
        self.assertEqual(self.student.enrollment_status, Student.STATUS_ACTIVE)
