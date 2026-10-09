"""Tests for admin CSV exports (FR13)."""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from Students.models import Assessment, AssessmentMark, Attendance, Course, Enrollment, User

from .helpers import (
    ADMIN_ID,
    LECTURER_ID,
    STUDENT_ID,
    LoggedInMixin,
    make_admin,
    make_lecturer,
    make_student,
)


class AdminExportBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.student = make_student(STUDENT_ID, first_name="Thandi", last_name="=Mokoena")
        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="+Web Dev", credits=12, lecture=cls.lecturer
        )
        Enrollment.objects.create(student=cls.student, course=cls.course)
        assessment = Assessment.objects.create(course=cls.course, name="=Exam", weight=Decimal("100"))
        AssessmentMark.objects.create(student=cls.student, assessment=assessment, percentage=Decimal("70"))
        Attendance.objects.create(
            student=cls.student, course=cls.course, class_date=date(2026, 3, 1), status=Attendance.STATUS_PRESENT
        )


class AdminExportAccessTests(AdminExportBase):
    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse("admin_export_csv"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_non_admins_are_forbidden(self):
        for user_id in (STUDENT_ID, LECTURER_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(reverse("admin_export_csv")).status_code, 403, user_id)
            self.assertEqual(
                self.client.get(reverse("admin_export_csv"), {"dataset": "users"}).status_code, 403, user_id
            )


class AdminExportCsvTests(AdminExportBase):
    def test_hub_page(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_export_csv"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="dataset"')
        self.assertContains(response, 'name="course"')
        self.assertContains(response, "Download CSV")

    def test_users_csv_escapes_formulas(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_export_csv"), {"dataset": "users"})
        self.assertEqual(response["Content-Type"], "text/csv")
        body = response.content.decode("utf-8")
        self.assertIn("'=Mokoena", body)
        self.assertIn(ADMIN_ID, body)

    def test_enrolments_attendance_and_marks(self):
        self.sign_in(ADMIN_ID)
        enrol = self.client.get(reverse("admin_export_csv"), {"dataset": "enrolments"}).content.decode("utf-8")
        self.assertIn(STUDENT_ID, enrol)
        self.assertIn("CMPG111", enrol)
        self.assertIn("'+Web Dev", enrol)

        attend = self.client.get(reverse("admin_export_csv"), {"dataset": "attendance"}).content.decode("utf-8")
        self.assertIn("Present", attend)
        self.assertIn(STUDENT_ID, attend)

        marks = self.client.get(reverse("admin_export_csv"), {"dataset": "marks"}).content.decode("utf-8")
        self.assertIn("'=Exam", marks)
        self.assertIn("70", marks)

    def test_course_filter_hides_other_courses(self):
        other = Course.objects.create(course_code="CMPG999", course_name="Other", credits=8, lecture=self.lecturer)
        extra = make_student("42104970")
        Enrollment.objects.create(student=extra, course=other)
        self.sign_in(ADMIN_ID)
        body = self.client.get(
            reverse("admin_export_csv"), {"dataset": "enrolments", "course": "CMPG111"}
        ).content.decode("utf-8")
        self.assertIn(STUDENT_ID, body)
        self.assertNotIn("42104970", body)
        self.assertNotIn("CMPG999", body)
