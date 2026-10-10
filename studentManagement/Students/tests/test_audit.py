"""Tests for append-only audit logging and the admin viewer (FR05)."""

from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Students.audit import describe_mark_change
from Students.models import Assessment, AssessmentMark, Attendance, AuditLog, Course, Enrollment, User
from Students.utils import DEFAULT_PASSWORD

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

NEW_PASSWORD = "EduTrack#Changed2026"


class AuditBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.student = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")
        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer
        )
        Enrollment.objects.create(student=cls.student, course=cls.course)
        cls.assessment = Assessment.objects.create(course=cls.course, name="Test 1", weight=Decimal("100"))

    def latest(self, action):
        return AuditLog.objects.filter(action=action).order_by("-id").first()


class AuditAccessTests(AuditBase):
    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(reverse("admin_audit_log"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_students_and_lecturers_are_forbidden(self):
        for user_id in (STUDENT_ID, LECTURER_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(reverse("admin_audit_log")).status_code, 403, user_id)

    def test_admin_can_open_the_viewer(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_audit_log"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="date_from"')
        self.assertContains(response, 'name="date_to"')
        self.assertContains(response, 'name="user_id"')
        self.assertContains(response, 'name="action"')
        self.assertContains(response, "cannot be edited or deleted")
        self.assertNotContains(response, "Yes, delete")
        self.assertNotContains(response, 'name="delete"')

    def test_viewer_rejects_post(self):
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.post(reverse("admin_audit_log")).status_code, 405)


class AuditEventTests(AuditBase):
    def test_login_and_logout_are_logged(self):
        response = self.client.post(
            reverse("login"),
            {"username": ADMIN_ID, "password": PASSWORD},
            REMOTE_ADDR="203.0.113.10",
        )
        self.assertEqual(response.status_code, 302)
        row = self.latest(AuditLog.ACTION_LOGIN)
        self.assertIsNotNone(row)
        self.assertEqual(row.actor.username, ADMIN_ID)
        self.assertEqual(row.target_id, ADMIN_ID)
        self.assertEqual(row.ip_address, "203.0.113.10")

        self.client.post(reverse("logout"))
        out = self.latest(AuditLog.ACTION_LOGOUT)
        self.assertIsNotNone(out)
        self.assertEqual(out.actor.username, ADMIN_ID)
        self.assertEqual(out.target_id, ADMIN_ID)

    def test_user_create_edit_deactivate_delete_and_password_reset(self):
        self.sign_in(ADMIN_ID)
        self.client.post(
            reverse("admin_create_user"),
            {
                "role": "student",
                "user_id": "S2104999",
                "first_name": "New",
                "last_name": "Student",
                "password": "",
            },
        )
        created = self.latest(AuditLog.ACTION_USER_CREATE)
        self.assertEqual(created.target_id, "S2104999")

        target = User.objects.get(username="S2104999")
        self.client.post(
            reverse("admin_edit_user", args=["S2104999"]),
            {"first_name": "Updated", "last_name": "Student", "email": "u@edutrack.ac.za", "role": "student"},
        )
        self.assertEqual(self.latest(AuditLog.ACTION_USER_EDIT).target_id, "S2104999")

        self.client.post(reverse("admin_toggle_active", args=["S2104999"]), {"action": "deactivate"})
        self.assertEqual(self.latest(AuditLog.ACTION_USER_DEACTIVATE).target_id, "S2104999")

        self.client.post(reverse("admin_toggle_active", args=["S2104999"]), {"action": "activate"})
        self.assertEqual(self.latest(AuditLog.ACTION_USER_ACTIVATE).target_id, "S2104999")

        self.client.post(reverse("admin_reset_password", args=["S2104999"]))
        self.assertEqual(self.latest(AuditLog.ACTION_PASSWORD_RESET).target_id, "S2104999")

        self.client.post(reverse("admin_delete_user", args=["S2104999"]), {"confirm_text": "S2104999"})
        deleted = self.latest(AuditLog.ACTION_USER_DELETE)
        self.assertEqual(deleted.target_id, "S2104999")
        self.assertFalse(User.objects.filter(username="S2104999").exists())
        # The log row is kept after the account is gone
        self.assertTrue(AuditLog.objects.filter(action=AuditLog.ACTION_USER_DELETE, target_id="S2104999").exists())

    def test_forced_password_change_is_logged(self):
        self.student.user.set_password(DEFAULT_PASSWORD)
        self.student.user.save(update_fields=["password"])
        self.assertTrue(self.client.login(username=STUDENT_ID, password=DEFAULT_PASSWORD))
        self.client.post(
            reverse("force_password_change"),
            {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        )
        row = self.latest(AuditLog.ACTION_PASSWORD_CHANGE)
        self.assertIsNotNone(row)
        self.assertEqual(row.target_id, STUDENT_ID)

    def test_mark_create_and_update_record_old_to_new(self):
        self.sign_in(LECTURER_ID)
        self.client.post(
            reverse("lecturer_mark_entry"),
            {"student_number": STUDENT_ID, "assessment": self.assessment.pk, "score": "80"},
        )
        created = self.latest(AuditLog.ACTION_MARK_CREATE)
        self.assertIsNotNone(created)
        self.assertIn("->", created.details)
        self.assertIn("80", created.details)

        self.client.post(
            reverse("lecturer_mark_entry"),
            {"student_number": STUDENT_ID, "assessment": self.assessment.pk, "score": "90"},
        )
        updated = self.latest(AuditLog.ACTION_MARK_UPDATE)
        self.assertIsNotNone(updated)
        self.assertIn("->", updated.details)
        self.assertIn("80", updated.details)
        self.assertIn("90", updated.details)
        self.assertEqual(AssessmentMark.objects.get(student=self.student, assessment=self.assessment).score, Decimal("90.00"))

    def test_course_create_delete_and_enrolment_changes(self):
        self.sign_in(ADMIN_ID)
        self.client.post(
            reverse("admin_create_course"),
            {"course_code": "CMPG500", "course_name": "New Course", "credits": "12", "max_capacity": "40"},
        )
        self.assertEqual(self.latest(AuditLog.ACTION_COURSE_CREATE).target_id, "CMPG500")

        extra = make_student("S2104960")
        self.client.post(
            reverse("admin_allocate_course"),
            {"course": "CMPG500", "student": extra.student_number},
        )
        self.assertEqual(self.latest(AuditLog.ACTION_ENROLMENT_ADD).target_id, "S2104960")

        self.client.post(reverse("admin_delete_course", args=["CMPG500"]), {"confirm": "yes"})
        self.assertEqual(self.latest(AuditLog.ACTION_COURSE_DELETE).target_id, "CMPG500")

        self.sign_in(STUDENT_ID)
        self.client.post(
            reverse("student_module_registration"),
            {"action": "drop", "course_code": "CMPG111"},
        )
        dropped = self.latest(AuditLog.ACTION_ENROLMENT_REMOVE)
        self.assertEqual(dropped.target_id, STUDENT_ID)
        self.assertIn("CMPG111", dropped.details)


class AuditViewerFilterTests(AuditBase):
    def test_filters_by_actor_action_and_date(self):
        self.sign_in(ADMIN_ID)
        AuditLog.objects.all().delete()
        now = timezone.now()
        AuditLog.objects.create(
            actor=self.admin.user,
            action=AuditLog.ACTION_LOGIN,
            target_type="User",
            target_id=ADMIN_ID,
            details="Signed in.",
        )
        other = AuditLog.objects.create(
            actor=self.lecturer.user,
            action=AuditLog.ACTION_LOGOUT,
            target_type="User",
            target_id=LECTURER_ID,
            details="Signed out.",
        )
        AuditLog.objects.filter(pk=other.pk).update(timestamp=now - timedelta(days=10))

        by_actor = self.client.get(reverse("admin_audit_log"), {"user_id": ADMIN_ID})
        ids = [row.actor.username for row in by_actor.context["rows"]]
        self.assertEqual(ids, [ADMIN_ID])

        by_action = self.client.get(reverse("admin_audit_log"), {"action": AuditLog.ACTION_LOGOUT})
        self.assertEqual([row.action for row in by_action.context["rows"]], [AuditLog.ACTION_LOGOUT])

        today = timezone.localdate().isoformat()
        by_date = self.client.get(reverse("admin_audit_log"), {"date_from": today, "date_to": today})
        actions = [row.action for row in by_date.context["rows"]]
        self.assertIn(AuditLog.ACTION_LOGIN, actions)
        self.assertNotIn(AuditLog.ACTION_LOGOUT, actions)

    def test_invalid_date_range_is_rejected(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(
            reverse("admin_audit_log"),
            {"date_from": "2026-05-10", "date_to": "2026-05-01"},
        )
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(list(response.context["rows"]), [])

    def test_pagination_and_empty_state(self):
        self.sign_in(ADMIN_ID)
        AuditLog.objects.all().delete()
        for index in range(21):
            AuditLog.objects.create(
                actor=self.admin.user,
                action=AuditLog.ACTION_LOGIN,
                target_type="User",
                target_id=ADMIN_ID,
                details=f"row {index}",
            )
        page1 = self.client.get(reverse("admin_audit_log"))
        self.assertEqual(len(page1.context["rows"]), 20)
        self.assertTrue(page1.context["page_obj"].has_next)
        page2 = self.client.get(reverse("admin_audit_log"), {"page": "2"})
        self.assertEqual(len(page2.context["rows"]), 1)

        AuditLog.objects.all().delete()
        empty = self.client.get(reverse("admin_audit_log"))
        self.assertContains(empty, "No audit entries found.")


class AttendanceAndConductAuditTests(AuditBase):
    def test_saving_attendance_and_logging_conduct_write_a_timestamped_row(self):
        self.sign_in(LECTURER_ID)
        today = timezone.localdate().isoformat()
        saved = self.client.post(
            reverse("lecturer_mark_attendance", args=["CMPG111"]),
            {"class_date": today, "status_S2104938": Attendance.STATUS_ABSENT},
        )
        self.assertEqual(saved.status_code, 302)
        attendance_row = self.latest(AuditLog.ACTION_ATTENDANCE_SAVE)
        self.assertIsNotNone(attendance_row)
        self.assertIsNotNone(attendance_row.timestamp)
        self.assertEqual(attendance_row.actor.username, LECTURER_ID)
        self.assertIn("CMPG111", attendance_row.details)

        logged = self.client.post(
            reverse("lecturer_conduct"),
            {
                "student_number": STUDENT_ID,
                "points": "-5",
                "description": "Left the lab early",
                "action_taken": "",
            },
        )
        self.assertEqual(logged.status_code, 302)
        conduct_row = self.latest(AuditLog.ACTION_CONDUCT_LOG)
        self.assertIsNotNone(conduct_row)
        self.assertIsNotNone(conduct_row.timestamp)
        self.assertIn(STUDENT_ID, conduct_row.details)


class DescribeMarkChangeTests(TestCase):
    def test_formats_old_to_new(self):
        self.assertEqual(describe_mark_change(None, Decimal("55.50")), "— -> 55.50%")
        self.assertEqual(describe_mark_change(Decimal("80.00"), Decimal("90.00")), "80.00% -> 90.00%")
