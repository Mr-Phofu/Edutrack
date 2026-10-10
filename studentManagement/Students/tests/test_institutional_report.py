"""Tests for the admin institutional report (FR12)."""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from Students.models import Assessment, AssessmentMark, Attendance, Course, Enrollment
from Students.reports import course_report_row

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


class ReportBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.s1 = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")
        cls.s2 = make_student(OTHER_STUDENT_ID, first_name="Bongani", last_name="Nkosi")
        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer
        )
        Enrollment.objects.create(student=cls.s1, course=cls.course)
        Enrollment.objects.create(student=cls.s2, course=cls.course)
        cls.assessment = Assessment.objects.create(course=cls.course, name="Exam", weight=Decimal("100"))
        AssessmentMark.objects.create(student=cls.s1, assessment=cls.assessment, score=Decimal("80"))
        AssessmentMark.objects.create(student=cls.s2, assessment=cls.assessment, score=Decimal("40"))
        Attendance.objects.create(
            student=cls.s1, course=cls.course, class_date=date(2026, 3, 1), status=Attendance.STATUS_PRESENT
        )
        Attendance.objects.create(
            student=cls.s2, course=cls.course, class_date=date(2026, 3, 1), status=Attendance.STATUS_ABSENT
        )
        Attendance.objects.create(
            student=cls.s2, course=cls.course, class_date=date(2026, 3, 2), status=Attendance.STATUS_ABSENT
        )
        Attendance.objects.create(
            student=cls.s2, course=cls.course, class_date=date(2026, 3, 3), status=Attendance.STATUS_PRESENT
        )


class ReportAccessTests(ReportBase):
    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse("admin_reports"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_students_and_lecturers_are_forbidden(self):
        for user_id in (STUDENT_ID, LECTURER_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(reverse("admin_reports")).status_code, 403, user_id)


class ReportCalculationTests(ReportBase):
    def test_course_average_pass_rate_distinction_and_at_risk(self):
        row = course_report_row(self.course)
        self.assertEqual(row["enrolled"], 2)
        self.assertEqual(row["average"], Decimal("60.00"))
        self.assertEqual(row["pass_rate"], Decimal("50.00"))
        self.assertEqual(row["distinctions"], 1)
        self.assertEqual(row["levels"][7], 1)
        self.assertEqual(row["levels"][3], 1)
        numbers = [item["student_number"] for item in row["at_risk"]]
        self.assertEqual(numbers, [OTHER_STUDENT_ID])
        self.assertTrue(any("mark" in reason for reason in row["at_risk"][0]["reasons"]))
        self.assertTrue(any("attendance" in reason for reason in row["at_risk"][0]["reasons"]))

    def test_view_renders_kpis_chart_container_and_pdf_hook(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_reports"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="report-container"')
        self.assertContains(response, 'id="export-pdf-button"')
        self.assertContains(response, "CMPG111")
        self.assertContains(response, OTHER_STUDENT_ID)
        self.assertContains(response, 'name="department"')
        self.assertContains(response, 'name="course"')
        self.assertContains(response, "chart.js")
        self.assertContains(response, "html2pdf")

    def test_course_filter(self):
        other = Course.objects.create(course_code="CMPG999", course_name="Other", credits=8, lecture=self.lecturer)
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_reports"), {"course": "CMPG111"})
        codes = [row["course_code"] for row in response.context["rows"]]
        self.assertEqual(codes, ["CMPG111"])
        self.assertNotIn(other.course_code, codes)

    def test_from_and_to_dates_limit_who_is_counted(self):
        self.sign_in(ADMIN_ID)
        open_page = self.client.get(reverse("admin_reports"))
        self.assertContains(open_page, 'name="date_from"')
        self.assertContains(open_page, 'name="date_to"')
        self.assertContains(open_page, ">From<")
        self.assertContains(open_page, ">To<")
        self.assertGreater(open_page.context["report"]["enrolled_total"], 0)

        limited = self.client.get(
            reverse("admin_reports"),
            {"date_from": "2000-01-01", "date_to": "2000-12-31"},
        )
        self.assertEqual(limited.context["report"]["enrolled_total"], 0)
        self.assertEqual(limited.context["date_from"].isoformat(), "2000-01-01")
        self.assertEqual(limited.context["date_to"].isoformat(), "2000-12-31")

    def test_empty_state(self):
        Course.objects.all().delete()
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_reports"))
        self.assertContains(response, "No courses found.")
        self.assertContains(response, "No at-risk students found.")
