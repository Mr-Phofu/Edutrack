"""Tests for publishing and unpublishing assessment marks."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from Students.models import Assessment, AssessmentMark, Course, Enrollment
from Students.reports import course_report_row
from Students.utils import course_mark_summary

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


class PublishMarksBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.other_lecturer = make_lecturer(OTHER_LECTURER_ID)
        cls.student = make_student(STUDENT_ID, first_name="Sam", last_name="Student")
        cls.other_student = make_student(OTHER_STUDENT_ID)
        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer
        )
        cls.other_course = Course.objects.create(
            course_code="CMPG999", course_name="Other", credits=12, lecture=cls.other_lecturer
        )
        Enrollment.objects.create(student=cls.student, course=cls.course)
        cls.exam = Assessment.objects.create(course=cls.course, name="Exam", weight=Decimal("100"))
        AssessmentMark.objects.create(student=cls.student, assessment=cls.exam, percentage=Decimal("80"))
        cls.foreign = Assessment.objects.create(course=cls.other_course, name="Hidden Exam", weight=Decimal("100"))
        cls.url = reverse("lecturer_publish_marks")


class PublishAccessTests(PublishMarksBase):
    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_students_and_admins_are_forbidden(self):
        for user_id in (STUDENT_ID, ADMIN_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(self.url).status_code, 403, user_id)

    def test_get_without_post_does_not_change_state(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.exam.refresh_from_db()
        self.assertTrue(self.exam.published)

    def test_lecturer_cannot_unpublish_another_lecturers_assessment(self):
        self.sign_in(LECTURER_ID)
        response = self.client.post(self.url, {"assessment_id": self.foreign.pk, "publish": "0"})
        self.assertEqual(response.status_code, 403)
        self.foreign.refresh_from_db()
        self.assertTrue(self.foreign.published)

    def test_post_without_csrf_is_rejected(self):
        self.sign_in(LECTURER_ID)
        csrf_client = self.client_class(enforce_csrf_checks=True)
        csrf_client.login(username=LECTURER_ID, password="EduTrack#Test2026")
        response = csrf_client.post(self.url, {"assessment_id": self.exam.pk, "publish": "0"})
        self.assertEqual(response.status_code, 403)
        self.exam.refresh_from_db()
        self.assertTrue(self.exam.published)


class PublishToggleTests(PublishMarksBase):
    def test_unpublish_then_publish(self):
        self.sign_in(LECTURER_ID)
        response = self.client.post(self.url, {"assessment_id": self.exam.pk, "publish": "0"})
        self.assertRedirects(response, self.url)
        self.exam.refresh_from_db()
        self.assertFalse(self.exam.published)

        response = self.client.post(self.url, {"assessment_id": self.exam.pk, "publish": "1"})
        self.assertRedirects(response, self.url)
        self.exam.refresh_from_db()
        self.assertTrue(self.exam.published)
        self.assertIsNotNone(self.exam.published_at)

    def test_page_lists_own_assessments_only(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url)
        self.assertContains(response, "Exam")
        self.assertContains(response, "Published")
        self.assertNotContains(response, "Hidden Exam")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'name="assessment_id"')
        self.assertContains(response, 'name="publish"')


class PublishedOnlyCalculationsTests(PublishMarksBase):
    def test_existing_assessments_default_to_published(self):
        self.assertTrue(self.exam.published)
        summary = course_mark_summary(self.student, self.course)
        self.assertEqual(summary["final_mark"], Decimal("80.00"))
        self.assertEqual(summary["assessments"][0]["name"], "Exam")

    def test_unpublished_marks_are_hidden_from_students_and_reports(self):
        self.exam.published = False
        self.exam.save(update_fields=["published"])

        student_summary = course_mark_summary(self.student, self.course)
        self.assertIsNone(student_summary["final_mark"])
        self.assertEqual(student_summary["assessments"], [])

        lecturer_summary = course_mark_summary(self.student, self.course, published_only=False)
        self.assertEqual(lecturer_summary["final_mark"], Decimal("80.00"))
        self.assertEqual(lecturer_summary["assessments"][0]["name"], "Exam")

        report = course_report_row(self.course)
        self.assertIsNone(report["average"])

        self.sign_in(STUDENT_ID)
        marks_page = self.client.get(reverse("student_marks"))
        self.assertEqual(marks_page.status_code, 200)
        self.assertNotContains(marks_page, "Exam")
        transcript = self.client.get(reverse("student_transcript"))
        self.assertIsNone(transcript.context["average"])

        self.sign_in(LECTURER_ID)
        roster = self.client.get(reverse("lecturer_roster") + "?course=CMPG111")
        self.assertContains(roster, "80.00")
        analytics = self.client.get(reverse("lecturer_analytics") + "?course=CMPG111")
        self.assertIsNone(analytics.context["report"]["average"])
