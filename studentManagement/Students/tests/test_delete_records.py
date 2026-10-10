"""Tests for FR08 deletes with confirmation: students and assessments."""

from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from Students.models import (
    Assessment,
    AssessmentMark,
    Attendance,
    AuditLog,
    Course,
    DisciplinaryHistory,
    Enrollment,
    Student,
    User,
)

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


class DeleteRecordsBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.other_lecturer = make_lecturer(OTHER_LECTURER_ID)
        cls.student = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")
        cls.other_student = make_student(OTHER_STUDENT_ID, first_name="Bongani", last_name="Nkosi")
        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer
        )
        cls.other_course = Course.objects.create(
            course_code="CMPG999", course_name="Other", credits=12, lecture=cls.other_lecturer
        )
        Enrollment.objects.create(student=cls.student, course=cls.course)
        Enrollment.objects.create(student=cls.other_student, course=cls.other_course)
        cls.assessment = Assessment.objects.create(course=cls.course, name="Test 1", weight=Decimal("40"))
        cls.exam = Assessment.objects.create(course=cls.course, name="Exam", weight=Decimal("60"))
        cls.foreign_assessment = Assessment.objects.create(
            course=cls.other_course, name="Foreign", weight=Decimal("100")
        )
        AssessmentMark.objects.create(student=cls.student, assessment=cls.assessment, score=Decimal("70"))
        Attendance.objects.create(student=cls.student, course=cls.course, class_date="2026-02-01", status="P")
        DisciplinaryHistory.objects.create(
            student=cls.student, points=-5, description="Late to class.", logged_by=cls.lecturer
        )


class DeleteStudentAccessTests(DeleteRecordsBase):
    def url(self, student_number=STUDENT_ID):
        return reverse("admin_delete_student", args=[student_number])

    def test_anonymous_is_sent_to_login(self):
        response = self.client.post(self.url(), {"confirm": "yes"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))
        self.assertTrue(Student.objects.filter(student_number=STUDENT_ID).exists())

    def test_wrong_roles_are_forbidden(self):
        for user_id in (STUDENT_ID, LECTURER_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.post(self.url(), {"confirm": "yes"}).status_code, 403, user_id)
        self.assertTrue(Student.objects.filter(student_number=STUDENT_ID).exists())
        self.assertTrue(Enrollment.objects.filter(student=self.student).exists())

    def test_get_is_rejected(self):
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.get(self.url()).status_code, 405)
        self.assertTrue(Student.objects.filter(student_number=STUDENT_ID).exists())

    def test_unknown_student_is_404(self):
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.post(self.url("S9999999"), {"confirm": "yes"}).status_code, 404)


class DeleteStudentTests(DeleteRecordsBase):
    def url(self, student_number=STUDENT_ID):
        return reverse("admin_delete_student", args=[student_number])

    def test_related_records_need_confirmation(self):
        self.sign_in(ADMIN_ID)
        for extra in ({}, {"confirm": "no"}, {"confirm": "YES"}):
            response = self.client.post(self.url(), extra)
            self.assertTrue(Student.objects.filter(student_number=STUDENT_ID).exists(), extra)
            self.assertTrue(Enrollment.objects.filter(student=self.student).exists(), extra)
            self.assertTrue(AssessmentMark.objects.filter(student=self.student).exists(), extra)
        self.assertRedirects(
            response,
            reverse("admin_edit_student", args=[STUDENT_ID]) + f"?confirm_delete={STUDENT_ID}",
            fetch_redirect_response=False,
        )

    def test_confirm_yes_deletes_student_and_cascades(self):
        self.sign_in(ADMIN_ID)
        response = self.client.post(self.url(), {"confirm": "yes"})
        self.assertRedirects(response, reverse("admin_user_list"), fetch_redirect_response=False)
        self.assertFalse(Student.objects.filter(student_number=STUDENT_ID).exists())
        self.assertFalse(User.objects.filter(username=STUDENT_ID).exists())
        self.assertFalse(Enrollment.objects.filter(student_id=STUDENT_ID).exists())
        self.assertFalse(AssessmentMark.objects.filter(student_id=STUDENT_ID).exists())
        self.assertFalse(Attendance.objects.filter(student_id=STUDENT_ID).exists())
        self.assertFalse(DisciplinaryHistory.objects.filter(student_id=STUDENT_ID).exists())
        self.assertTrue(Student.objects.filter(student_number=OTHER_STUDENT_ID).exists())
        self.assertTrue(Course.objects.filter(course_code="CMPG111").exists())
        self.assertTrue(Assessment.objects.filter(pk=self.assessment.pk).exists())
        row = AuditLog.objects.filter(action=AuditLog.ACTION_USER_DELETE, target_id=STUDENT_ID).first()
        self.assertIsNotNone(row)
        self.assertEqual(row.target_type, "Student")

    def test_empty_student_needs_no_confirmation(self):
        empty = make_student("S2104950", first_name="Neo")
        self.sign_in(ADMIN_ID)
        self.client.post(self.url(empty.student_number))
        self.assertFalse(Student.objects.filter(student_number="S2104950").exists())
        self.assertFalse(User.objects.filter(username="S2104950").exists())

    def test_edit_page_has_csrf_and_confirm_prompt(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_edit_student", args=[STUDENT_ID]))
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, reverse("admin_delete_student", args=[STUDENT_ID]))
        self.assertContains(response, 'id="deleteStudentModal"')
        self.assertContains(response, "Are you sure you want to delete this student")
        self.assertNotContains(response, "return confirm(")
        self.assertContains(response, "Delete student")

    def test_edit_page_shows_confirm_banner_after_unconfirmed_post(self):
        self.sign_in(ADMIN_ID)
        self.client.post(self.url())
        response = self.client.get(reverse("admin_edit_student", args=[STUDENT_ID]) + f"?confirm_delete={STUDENT_ID}")
        self.assertContains(response, 'id="confirm-delete-alert"')
        self.assertContains(response, "Yes, delete student")
        self.assertContains(response, 'name="confirm"')


class DeleteAssessmentAccessTests(DeleteRecordsBase):
    def url(self, assessment=None):
        return reverse("lecturer_delete_assessment", args=[(assessment or self.assessment).pk])

    def test_anonymous_is_sent_to_login(self):
        response = self.client.post(self.url(), {"confirm": "yes"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))
        self.assertTrue(Assessment.objects.filter(pk=self.assessment.pk).exists())

    def test_wrong_roles_are_forbidden(self):
        for user_id in (STUDENT_ID, ADMIN_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.post(self.url(), {"confirm": "yes"}).status_code, 403, user_id)
        self.assertTrue(Assessment.objects.filter(pk=self.assessment.pk).exists())
        self.assertTrue(AssessmentMark.objects.filter(assessment=self.assessment).exists())

    def test_lecturer_cannot_delete_another_lecturers_assessment(self):
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.post(self.url(self.foreign_assessment), {"confirm": "yes"}).status_code, 403)
        self.assertTrue(Assessment.objects.filter(pk=self.foreign_assessment.pk).exists())

    def test_get_is_rejected(self):
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.get(self.url()).status_code, 405)
        self.assertTrue(Assessment.objects.filter(pk=self.assessment.pk).exists())

    def test_missing_assessment_is_404(self):
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.post(reverse("lecturer_delete_assessment", args=[99999]), {"confirm": "yes"}).status_code, 404)


class DeleteAssessmentTests(DeleteRecordsBase):
    def url(self, assessment=None):
        return reverse("lecturer_delete_assessment", args=[(assessment or self.assessment).pk])

    def test_marks_need_confirmation(self):
        self.sign_in(LECTURER_ID)
        for extra in ({}, {"confirm": "no"}, {"confirm": "YES"}):
            response = self.client.post(self.url(), extra)
            self.assertTrue(Assessment.objects.filter(pk=self.assessment.pk).exists(), extra)
            self.assertTrue(AssessmentMark.objects.filter(assessment=self.assessment).exists(), extra)
        self.assertRedirects(
            response,
            reverse("lecturer_mark_entry") + f"?confirm_delete={self.assessment.pk}",
            fetch_redirect_response=False,
        )

    def test_confirm_yes_deletes_assessment_and_marks(self):
        self.sign_in(LECTURER_ID)
        response = self.client.post(self.url(), {"confirm": "yes"})
        self.assertRedirects(response, reverse("lecturer_mark_entry"), fetch_redirect_response=False)
        self.assertFalse(Assessment.objects.filter(pk=self.assessment.pk).exists())
        self.assertFalse(AssessmentMark.objects.filter(assessment_id=self.assessment.pk).exists())
        self.assertTrue(Assessment.objects.filter(pk=self.exam.pk).exists())
        self.assertTrue(Enrollment.objects.filter(student=self.student, course=self.course).exists())
        self.assertTrue(Student.objects.filter(student_number=STUDENT_ID).exists())
        row = AuditLog.objects.filter(
            action=AuditLog.ACTION_ASSESSMENT_DELETE, target_id=str(self.assessment.pk)
        ).first()
        self.assertIsNotNone(row)

    def test_empty_assessment_needs_no_confirmation(self):
        self.sign_in(LECTURER_ID)
        self.client.post(self.url(self.exam))
        self.assertFalse(Assessment.objects.filter(pk=self.exam.pk).exists())
        self.assertTrue(Assessment.objects.filter(pk=self.assessment.pk).exists())

    def test_mark_entry_page_has_csrf_and_confirm_prompt(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(reverse("lecturer_mark_entry"))
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, reverse("lecturer_delete_assessment", args=[self.assessment.pk]))
        self.assertContains(response, "Are you sure you want to delete this assessment")
        self.assertContains(response, 'name="confirm" value="yes"')
        self.assertNotContains(response, "return confirm(")

    def test_mark_entry_shows_confirm_banner_after_unconfirmed_post(self):
        self.sign_in(LECTURER_ID)
        self.client.post(self.url())
        response = self.client.get(reverse("lecturer_mark_entry") + f"?confirm_delete={self.assessment.pk}")
        self.assertContains(response, 'id="confirm-delete-alert"')
        self.assertContains(response, "Yes, delete assessment")
        self.assertContains(response, "Test 1")
