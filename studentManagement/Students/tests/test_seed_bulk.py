"""Tests for the NFR01 bulk seed command and search-over-500 timing."""

import time
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from Students.models import Course, Student, User

from .helpers import ADMIN_ID, PASSWORD, LoggedInMixin, make_admin, make_student


class SeedBulkCommandTests(LoggedInMixin, TestCase):
    def test_creates_500_students_and_is_idempotent(self):
        call_command("seed_bulk", stdout=StringIO())
        bulk_students = Student.objects.filter(user__first_name="BulkSeed")
        self.assertGreaterEqual(bulk_students.count(), 500)
        first = User.objects.get(username="48000000")
        self.assertEqual(first.role, User.ROLE_STUDENT)
        self.assertTrue(first.check_password("BulkSeed#2026"))
        self.assertTrue(first.username.startswith("4") or first.username.startswith("5"))
        self.assertEqual(len(first.username), 8)
        self.assertTrue(Course.objects.filter(course_code__startswith="BLK").exists())

        counts = (
            User.objects.filter(first_name="BulkSeed").count(),
            Course.objects.filter(course_code__startswith="BLK").count(),
        )
        call_command("seed_bulk", stdout=StringIO())
        self.assertEqual(
            counts,
            (
                User.objects.filter(first_name="BulkSeed").count(),
                Course.objects.filter(course_code__startswith="BLK").count(),
            ),
        )

    def test_clear_removes_only_generated_records(self):
        call_command("seed_bulk", stdout=StringIO())
        keep = make_student("51234567")
        call_command("seed_bulk", "--clear", stdout=StringIO())
        self.assertFalse(User.objects.filter(first_name="BulkSeed").exists())
        self.assertFalse(Course.objects.filter(course_code__startswith="BLK").exists())
        self.assertTrue(Student.objects.filter(student_number=keep.student_number).exists())

    def test_search_over_500_students_stays_under_three_seconds(self):
        call_command("seed_bulk", stdout=StringIO())
        make_admin(ADMIN_ID)
        self.sign_in(ADMIN_ID, password=PASSWORD)
        started = time.perf_counter()
        response = self.client.get(reverse("admin_search"), {"q": "BulkSeed", "entity": "student"})
        elapsed = time.perf_counter() - started
        self.assertEqual(response.status_code, 200)
        self.assertGreaterEqual(response.context["page_obj"].paginator.count, 500)
        self.assertLess(elapsed, 3.0)
