"""archive_expired archives aged users and courses, then deletes them."""

from datetime import timedelta
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Students.models import Assessment, AssessmentMark, Attendance, Course, DisciplinaryHistory, Enrollment, User
from Students.retention import archive_expired

from .helpers import ADMIN_ID, PASSWORD, LoggedInMixin, make_admin, make_lecturer, make_student

OLD_STUDENT = "S0000006"
RECENT_STUDENT = "S0000007"


def _years_ago(years):
    moment = timezone.now()
    return moment.replace(year=moment.year - years)


class ArchiveExpiredTests(LoggedInMixin, TestCase):
    def setUp(self):
        self.admin = make_admin(ADMIN_ID)
        self.lecturer = make_lecturer("L0010099")
        self.old_student = make_student(OLD_STUDENT, first_name="Old")
        self.recent_student = make_student(RECENT_STUDENT, first_name="Recent")
        User.objects.filter(username=OLD_STUDENT).update(date_joined=_years_ago(6))
        User.objects.filter(username=RECENT_STUDENT).update(date_joined=_years_ago(1))

        self.old_course = Course.objects.create(course_code="OLD101", course_name="Old Course", credits=8)
        self.recent_course = Course.objects.create(
            course_code="NEW101", course_name="New Course", credits=8, lecture=self.lecturer
        )
        Course.objects.filter(pk="OLD101").update(created_at=_years_ago(6))
        Course.objects.filter(pk="NEW101").update(created_at=_years_ago(1))

        Enrollment.objects.create(student=self.recent_student, course=self.recent_course)
        old_enrolment = Enrollment.objects.create(student=self.recent_student, course=self.old_course)
        Enrollment.objects.filter(pk=old_enrolment.pk).update(enrollment_date=timezone.localdate() - timedelta(days=365 * 6))

        assessment = Assessment.objects.create(course=self.recent_course, name="Exam", weight=Decimal("100"))
        old_mark = AssessmentMark.objects.create(
            student=self.recent_student, assessment=assessment, score=Decimal("50")
        )
        AssessmentMark.objects.filter(pk=old_mark.pk).update(
            date_recorded=timezone.localdate() - timedelta(days=365 * 6)
        )

        Attendance.objects.create(
            student=self.recent_student,
            course=self.recent_course,
            class_date=timezone.localdate() - timedelta(days=365 * 6),
            status=Attendance.STATUS_ABSENT,
        )
        Attendance.objects.create(
            student=self.recent_student,
            course=self.recent_course,
            class_date=timezone.localdate(),
            status=Attendance.STATUS_PRESENT,
        )
        old_conduct = DisciplinaryHistory.objects.create(
            student=self.recent_student, description="Old incident", points=-1
        )
        DisciplinaryHistory.objects.filter(pk=old_conduct.pk).update(
            incident_date=timezone.localdate() - timedelta(days=365 * 6)
        )

    def test_command_archives_old_rows_and_leaves_a_new_user(self):
        out = StringIO()
        call_command("archive_expired", stdout=out)
        text = out.getvalue()
        self.assertIn("Archived 1 user(s) and 1 course(s).", text)
        self.assertIn("Deleted 0 user(s)", text)

        old_user = User.objects.get(username=OLD_STUDENT)
        self.assertTrue(old_user.is_archived)
        self.assertTrue(Course.objects.get(pk="OLD101").is_archived)
        recent = User.objects.get(username=RECENT_STUDENT)
        self.assertTrue(User.objects.filter(username=RECENT_STUDENT).exists())
        self.assertFalse(recent.is_archived)
        self.assertFalse(Course.objects.get(pk="NEW101").is_archived)
        # A mark or attendance row on a young student is not deleted just because the date is old.
        self.assertTrue(Attendance.objects.filter(status=Attendance.STATUS_ABSENT).exists())
        self.assertTrue(Attendance.objects.filter(status=Attendance.STATUS_PRESENT).exists())
        self.assertTrue(AssessmentMark.objects.filter(score=Decimal("50")).exists())
        self.assertTrue(DisciplinaryHistory.objects.exists())
        self.assertTrue(Enrollment.objects.filter(course_id="NEW101").exists())

    def test_rows_already_archived_for_five_years_are_deleted(self):
        User.objects.filter(username=OLD_STUDENT).update(is_archived=True, archived_at=_years_ago(6))
        Course.objects.filter(pk="OLD101").update(is_archived=True, archived_at=_years_ago(6))
        result = archive_expired()
        self.assertEqual(result["users_deleted"], 1)
        self.assertEqual(result["courses_deleted"], 1)
        self.assertFalse(User.objects.filter(username=OLD_STUDENT).exists())
        self.assertFalse(Course.objects.filter(pk="OLD101").exists())
        self.assertTrue(User.objects.filter(username=RECENT_STUDENT).exists())
        self.assertTrue(Course.objects.filter(pk="NEW101").exists())

    def test_last_active_admin_is_not_archived(self):
        User.objects.filter(username=ADMIN_ID).update(date_joined=_years_ago(6))
        archive_expired()
        admin = User.objects.get(username=ADMIN_ID)
        self.assertFalse(admin.is_archived)
        self.assertTrue(admin.is_active)

    def test_archive_page_runs_the_job(self):
        self.sign_in(ADMIN_ID)
        self.client.get(reverse("admin_archive"))
        self.assertTrue(User.objects.get(username=OLD_STUDENT).is_archived)
        self.assertTrue(User.objects.filter(username=RECENT_STUDENT).exists())
        self.assertFalse(User.objects.get(username=RECENT_STUDENT).is_archived)

    def test_admin_dashboard_does_not_run_the_job_during_tests(self):
        self.assertTrue(self.client.login(username=ADMIN_ID, password=PASSWORD))
        self.client.get(reverse("admin_dashboard"))
        self.assertTrue(User.objects.filter(username=OLD_STUDENT).exists())
        self.assertFalse(User.objects.get(username=OLD_STUDENT).is_archived)
        self.assertTrue(Course.objects.filter(pk="OLD101").exists())
        self.assertFalse(Course.objects.get(pk="OLD101").is_archived)
