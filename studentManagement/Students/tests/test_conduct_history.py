"""Tests for disciplinary history list and CSV export (FR16)."""

import csv
import io

from django.test import TestCase
from django.urls import reverse

from Students.models import Course, DisciplinaryHistory, Enrollment
from Students.viewhelpers import csv_safe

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


class ConductHistoryBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.s1 = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")
        cls.s2 = make_student(OTHER_STUDENT_ID, first_name="Bongani", last_name="Nkosi")
        course = Course.objects.create(course_code="CMPG111", course_name="Web", credits=12, lecture=cls.lecturer)
        Enrollment.objects.create(student=cls.s1, course=course)
        cls.own = DisciplinaryHistory.objects.create(
            student=cls.s1, description="Helped a classmate", action_taken="Merit", points=5, logged_by=cls.lecturer
        )
        cls.other = DisciplinaryHistory.objects.create(
            student=cls.s2,
            description="=CMD('calc')",
            action_taken="+Follow up",
            points=-10,
            logged_by=cls.lecturer,
        )


class ConductAccessTests(ConductHistoryBase):
    def test_anonymous_is_sent_to_login(self):
        for name in ("admin_conduct_history", "admin_conduct_export", "student_conduct_record"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertTrue(response.url.startswith(reverse("login")), name)

    def test_wrong_roles(self):
        self.sign_in(STUDENT_ID)
        self.assertEqual(self.client.get(reverse("admin_conduct_history")).status_code, 403)
        self.assertEqual(self.client.get(reverse("admin_conduct_export")).status_code, 403)
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.get(reverse("admin_conduct_history")).status_code, 403)
        self.assertEqual(self.client.get(reverse("student_conduct_record")).status_code, 403)
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.get(reverse("student_conduct_record")).status_code, 403)


class ConductListTests(ConductHistoryBase):
    def test_admin_sees_every_incident_and_can_filter(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_conduct_history"))
        self.assertEqual(response.status_code, 200)
        ids = [row.pk for row in response.context["rows"]]
        self.assertEqual(sorted(ids), sorted([self.own.pk, self.other.pk]))
        self.assertContains(response, 'name="student_number"')
        self.assertContains(response, 'name="date_from"')

        filtered = self.client.get(reverse("admin_conduct_history"), {"student_number": STUDENT_ID})
        self.assertEqual([row.pk for row in filtered.context["rows"]], [self.own.pk])

    def test_student_sees_only_own_incidents(self):
        self.sign_in(STUDENT_ID)
        response = self.client.get(reverse("student_conduct_record"))
        self.assertEqual(response.status_code, 200)
        ids = [row.pk for row in response.context["rows"]]
        self.assertEqual(ids, [self.own.pk])
        self.assertNotContains(response, OTHER_STUDENT_ID)
        self.assertContains(response, "Good Standing")

    def test_empty_state(self):
        DisciplinaryHistory.objects.all().delete()
        self.sign_in(ADMIN_ID)
        self.assertContains(self.client.get(reverse("admin_conduct_history")), "No conduct incidents found.")


class ConductCsvTests(ConductHistoryBase):
    def test_csv_is_formula_injection_safe(self):
        self.assertEqual(csv_safe("=CMD('calc')"), "'=CMD('calc')")
        self.assertEqual(csv_safe("+Follow up"), "'+Follow up")
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_conduct_export"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        body = response.content.decode("utf-8")
        self.assertIn("'=CMD('calc')", body)
        self.assertIn("'+Follow up", body)
        reader = csv.reader(io.StringIO(body))
        rows = list(reader)
        self.assertEqual(rows[0][0], "Date")
        student_ids = [row[1] for row in rows[1:]]
        self.assertIn(STUDENT_ID, student_ids)
        self.assertIn(OTHER_STUDENT_ID, student_ids)

    def test_csv_respects_student_filter(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_conduct_export"), {"student_number": STUDENT_ID})
        body = response.content.decode("utf-8")
        self.assertIn(STUDENT_ID, body)
        self.assertNotIn(OTHER_STUDENT_ID, body)
