"""Tests for lecturer analytics and admin dashboard widgets (FR15)."""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from Students.models import Assessment, AssessmentMark, Attendance, Course, Enrollment

from .helpers import (
    ADMIN_ID,
    LECTURER_ID,
    OTHER_LECTURER_ID,
    OTHER_STUDENT_ID,
    STUDENT_ID,
    LoggedInMixin,
    make_admin,
    make_lecturer,
    make_student,
)


class AnalyticsBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.other_lecturer = make_lecturer(OTHER_LECTURER_ID)
        cls.s1 = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")
        cls.s2 = make_student(OTHER_STUDENT_ID, first_name="Bongani", last_name="Nkosi")
        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer
        )
        Enrollment.objects.create(student=cls.s1, course=cls.course)
        Enrollment.objects.create(student=cls.s2, course=cls.course)
        exam = Assessment.objects.create(course=cls.course, name="Exam", weight=Decimal("100"))
        AssessmentMark.objects.create(student=cls.s1, assessment=exam, percentage=Decimal("80"))
        AssessmentMark.objects.create(student=cls.s2, assessment=exam, percentage=Decimal("40"))
        Attendance.objects.create(
            student=cls.s1, course=cls.course, class_date=date(2026, 3, 1), status=Attendance.STATUS_PRESENT
        )
        Attendance.objects.create(
            student=cls.s2, course=cls.course, class_date=date(2026, 3, 1), status=Attendance.STATUS_ABSENT
        )


class LecturerAnalyticsTests(AnalyticsBase):
    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse("lecturer_analytics"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_wrong_roles_are_forbidden(self):
        for user_id in (STUDENT_ID, ADMIN_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(reverse("lecturer_analytics")).status_code, 403, user_id)

    def test_lecturer_sees_own_course_stats_and_at_risk(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(reverse("lecturer_analytics"), {"course": "CMPG111"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["report"]["average"], Decimal("60.00"))
        numbers = [row["student_number"] for row in response.context["report"]["at_risk"]]
        self.assertEqual(numbers, [OTHER_STUDENT_ID])
        self.assertContains(response, "gradeChart")
        self.assertContains(response, "chart.js")

    def test_lecturer_cannot_open_another_lecturers_course(self):
        Course.objects.create(course_code="CMPG999", course_name="Other", credits=8, lecture=self.other_lecturer)
        self.sign_in(LECTURER_ID)
        response = self.client.get(reverse("lecturer_analytics"), {"course": "CMPG999"})
        selected = response.context["selected_course"]
        self.assertNotEqual(getattr(selected, "course_code", None), "CMPG999")


class AdminDashboardAnalyticsTests(AnalyticsBase):
    def test_admin_dashboard_includes_chart_widget(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "adminAverageChart")
        self.assertGreaterEqual(response.context["at_risk_count"], 1)
        self.assertEqual(response.context["overall_average"], Decimal("60.00"))
