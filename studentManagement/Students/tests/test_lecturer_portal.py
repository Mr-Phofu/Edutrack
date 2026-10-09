"""Tests for the lecturer portal: bulk mark entry, attendance register and CSV marksheet."""

import csv
import io
from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from Students.models import Assessment, AssessmentMark, Attendance, Course, Enrollment

from .helpers import (
    ADMIN_ID,
    LECTURER_ID,
    OTHER_LECTURER_ID,
    LoggedInMixin,
    make_admin,
    make_lecturer,
    make_student,
)

S1 = "42104938"
S2 = "42104939"
S3 = "42104940"  # not enrolled in the course


class LecturerPortalBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.other_lecturer = make_lecturer(OTHER_LECTURER_ID)
        cls.s1 = make_student(S1, first_name="Alice", last_name="Adams")
        cls.s2 = make_student(S2, first_name="Bob", last_name="Brown")
        cls.s3 = make_student(S3, first_name="Cara", last_name="Clark")

        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer
        )
        cls.other_course = Course.objects.create(
            course_code="CMPG999", course_name="Other", credits=12, lecture=cls.other_lecturer
        )
        Enrollment.objects.create(student=cls.s1, course=cls.course)
        Enrollment.objects.create(student=cls.s2, course=cls.course)
        Enrollment.objects.create(student=cls.s3, course=cls.other_course)

        cls.test_1 = Assessment.objects.create(course=cls.course, name="Test 1", weight=Decimal("40"))
        cls.exam = Assessment.objects.create(course=cls.course, name="Exam", weight=Decimal("60"))
        cls.other_assessment = Assessment.objects.create(
            course=cls.other_course, name="Other Test", weight=Decimal("100")
        )


# ---------------------------------------------------------------------------
# bulk_mark_entry
# ---------------------------------------------------------------------------


class BulkMarkEntryTests(LecturerPortalBase):
    def url(self, assessment=None, course=None):
        return reverse(
            "lecturer_bulk_mark_entry",
            args=[(course or self.course).course_code, (assessment or self.test_1).pk],
        )

    def post_marks(self, s1="", s2="", assessment=None):
        return self.client.post(self.url(assessment), {f"mark_{S1}": s1, f"mark_{S2}": s2})

    # -- access control --

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_wrong_roles_are_forbidden(self):
        for user_id in (S1, ADMIN_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(self.url()).status_code, 403, user_id)
            self.assertEqual(self.post_marks("50", "50").status_code, 403, user_id)
        self.assertFalse(AssessmentMark.objects.exists())

    def test_lecturer_cannot_use_another_lecturers_course(self):
        self.sign_in(OTHER_LECTURER_ID)
        self.assertEqual(self.client.get(self.url()).status_code, 403)
        self.assertEqual(self.post_marks("50", "50").status_code, 403)
        self.assertFalse(AssessmentMark.objects.exists())

    def test_missing_course_or_mismatched_assessment_is_404(self):
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.get(reverse("lecturer_bulk_mark_entry", args=["NOPE", self.test_1.pk])).status_code, 404)
        # An assessment that belongs to a different course
        self.assertEqual(self.client.get(self.url(assessment=self.other_assessment)).status_code, 404)

    # -- page --

    def test_page_lists_enrolled_students_only_with_csrf(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, f'name="mark_{S1}"')
        self.assertContains(response, f'name="mark_{S2}"')
        self.assertNotContains(response, f'name="mark_{S3}"')

    def test_page_shows_empty_state_when_nobody_is_enrolled(self):
        Enrollment.objects.filter(course=self.course).delete()
        self.sign_in(LECTURER_ID)
        self.assertContains(self.client.get(self.url()), "No students are enrolled in this course yet.")

    def test_existing_marks_are_prefilled(self):
        AssessmentMark.objects.create(student=self.s1, assessment=self.test_1, percentage=Decimal("61.5"))
        self.sign_in(LECTURER_ID)
        self.assertContains(self.client.get(self.url()), 'value="61.50"')

    # -- saving --

    def test_valid_submission_saves_marks_for_every_row(self):
        self.sign_in(LECTURER_ID)
        response = self.post_marks("55.5", "70")
        self.assertRedirects(response, self.url(), fetch_redirect_response=False)
        first = AssessmentMark.objects.get(student=self.s1, assessment=self.test_1)
        second = AssessmentMark.objects.get(student=self.s2, assessment=self.test_1)
        self.assertEqual((first.percentage, second.percentage), (Decimal("55.50"), Decimal("70.00")))
        self.assertEqual(first.recorded_by, self.lecturer)

    def test_saving_again_updates_instead_of_duplicating(self):
        self.sign_in(LECTURER_ID)
        self.post_marks("55", "70")
        self.post_marks("60", "")
        self.assertEqual(AssessmentMark.objects.filter(assessment=self.test_1).count(), 2)
        self.assertEqual(AssessmentMark.objects.get(student=self.s1, assessment=self.test_1).percentage, Decimal("60.00"))
        # The blank box left the second mark alone
        self.assertEqual(AssessmentMark.objects.get(student=self.s2, assessment=self.test_1).percentage, Decimal("70.00"))

    def test_blank_rows_are_skipped(self):
        self.sign_in(LECTURER_ID)
        self.post_marks("40", "")
        self.assertEqual(AssessmentMark.objects.count(), 1)

    def test_students_from_other_courses_are_ignored(self):
        self.sign_in(LECTURER_ID)
        self.client.post(self.url(), {f"mark_{S1}": "50", f"mark_{S3}": "99"})
        self.assertFalse(AssessmentMark.objects.filter(student=self.s3).exists())
        self.assertTrue(AssessmentMark.objects.filter(student=self.s1).exists())

    # -- validation boundaries --

    def test_boundary_values_0_and_100_are_accepted(self):
        self.sign_in(LECTURER_ID)
        self.post_marks("0", "100")
        self.assertEqual(AssessmentMark.objects.get(student=self.s1).percentage, Decimal("0.00"))
        self.assertEqual(AssessmentMark.objects.get(student=self.s2).percentage, Decimal("100.00"))

    def test_values_just_outside_the_range_are_rejected(self):
        self.sign_in(LECTURER_ID)
        for bad in ("-0.01", "-1", "100.01", "101", "abc", "1e3", "NaN", "50.123"):
            response = self.post_marks(bad, "")
            self.assertEqual(response.status_code, 200, bad)
            self.assertIn(f"mark_{S1}", response.context["form"].errors, bad)
        self.assertFalse(AssessmentMark.objects.exists())

    def test_one_bad_row_means_nothing_is_saved(self):
        # Design decision: the form is all-or-nothing, so a good row is not saved next to a bad one
        self.sign_in(LECTURER_ID)
        response = self.post_marks("80", "101")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(AssessmentMark.objects.exists())
        form = response.context["form"]
        self.assertNotIn(f"mark_{S1}", form.errors)
        self.assertIn(f"mark_{S2}", form.errors)
        # Per-row error is shown, and the good value stays in the box for the lecturer
        self.assertContains(response, "Ensure this value is less than or equal to 100")
        self.assertContains(response, 'value="80"')
        self.assertContains(response, "nothing was saved")

    def test_failed_save_does_not_change_existing_marks(self):
        AssessmentMark.objects.create(student=self.s1, assessment=self.test_1, percentage=Decimal("33"))
        self.sign_in(LECTURER_ID)
        self.post_marks("90", "-5")
        self.assertEqual(AssessmentMark.objects.get(student=self.s1).percentage, Decimal("33.00"))


# ---------------------------------------------------------------------------
# mark_attendance
# ---------------------------------------------------------------------------


class MarkAttendanceTests(LecturerPortalBase):
    def url(self, course=None, date=None):
        url = reverse("lecturer_mark_attendance", args=[(course or self.course).course_code])
        return f"{url}?date={date}" if date else url

    def post_register(self, class_date, s1="P", s2="P", **extra):
        data = {"class_date": str(class_date)}
        if s1 is not None:
            data[f"status_{S1}"] = s1
        if s2 is not None:
            data[f"status_{S2}"] = s2
        data.update(extra)
        return self.client.post(self.url(), data)

    # -- access control --

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_wrong_roles_and_other_lecturers_are_forbidden(self):
        for user_id in (S1, ADMIN_ID, OTHER_LECTURER_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(self.url()).status_code, 403, user_id)
            self.assertEqual(self.post_register(timezone.localdate()).status_code, 403, user_id)
        self.assertFalse(Attendance.objects.exists())

    def test_missing_course_is_404(self):
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.get(reverse("lecturer_mark_attendance", args=["NOPE"])).status_code, 404)

    # -- page and date handling --

    def test_roster_checklist_defaults_to_today_with_all_options(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["class_date"], timezone.localdate())
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        for label in ("Present", "Absent", "Excused"):
            self.assertContains(response, label)
        self.assertContains(response, f'name="status_{S1}"')
        self.assertNotContains(response, f'name="status_{S3}"')
        # With no record yet, everyone starts as Present
        self.assertEqual(response.context["form"].initial[f"status_{S1}"], "P")

    def test_date_query_parameter_selects_the_day_and_loads_saved_statuses(self):
        day = timezone.localdate() - timedelta(days=3)
        Attendance.objects.create(student=self.s1, course=self.course, class_date=day, status="A")
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url(date=day.isoformat()))
        self.assertEqual(response.context["class_date"], day)
        self.assertEqual(response.context["form"].initial[f"status_{S1}"], "A")

    def test_bad_or_future_dates_fall_back_to_today(self):
        self.sign_in(LECTURER_ID)
        future = (timezone.localdate() + timedelta(days=2)).isoformat()
        for bad in ("not-a-date", "2026-13-45", future):
            response = self.client.get(self.url(date=bad))
            self.assertEqual(response.status_code, 200, bad)
            self.assertEqual(response.context["class_date"], timezone.localdate(), bad)

    def test_empty_state_when_nobody_is_enrolled(self):
        Enrollment.objects.filter(course=self.course).delete()
        self.sign_in(LECTURER_ID)
        self.assertContains(self.client.get(self.url()), "No students are enrolled in this course yet.")

    # -- saving --

    def test_saving_creates_a_record_per_student(self):
        self.sign_in(LECTURER_ID)
        day = timezone.localdate() - timedelta(days=1)
        response = self.post_register(day, s1="P", s2="E")
        self.assertRedirects(response, self.url(date=day.isoformat()), fetch_redirect_response=False)
        self.assertEqual(Attendance.objects.get(student=self.s1, class_date=day).status, "P")
        self.assertEqual(Attendance.objects.get(student=self.s2, class_date=day).status, "E")

    def test_saving_again_for_the_same_date_updates_not_duplicates(self):
        self.sign_in(LECTURER_ID)
        day = timezone.localdate()
        self.post_register(day, s1="P", s2="P")
        self.post_register(day, s1="A", s2="E")
        self.assertEqual(Attendance.objects.filter(course=self.course).count(), 2)
        self.assertEqual(Attendance.objects.get(student=self.s1, class_date=day).status, "A")
        self.assertEqual(Attendance.objects.get(student=self.s2, class_date=day).status, "E")

    def test_invalid_status_saves_nothing(self):
        self.sign_in(LECTURER_ID)
        response = self.post_register(timezone.localdate(), s1="P", s2="Z")
        self.assertEqual(response.status_code, 200)
        self.assertIn(f"status_{S2}", response.context["form"].errors)
        self.assertFalse(Attendance.objects.exists())

    def test_missing_status_saves_nothing(self):
        self.sign_in(LECTURER_ID)
        response = self.post_register(timezone.localdate(), s1="P", s2=None)
        self.assertEqual(response.status_code, 200)
        self.assertIn(f"status_{S2}", response.context["form"].errors)
        self.assertFalse(Attendance.objects.exists())

    def test_future_or_bad_date_in_post_saves_nothing(self):
        self.sign_in(LECTURER_ID)
        for bad in (timezone.localdate() + timedelta(days=1), "garbage", ""):
            response = self.post_register(bad)
            self.assertEqual(response.status_code, 200, bad)
            self.assertIn("class_date", response.context["form"].errors, bad)
        self.assertFalse(Attendance.objects.exists())

    def test_other_students_in_the_post_are_ignored(self):
        self.sign_in(LECTURER_ID)
        self.post_register(timezone.localdate(), **{f"status_{S3}": "A"})
        self.assertFalse(Attendance.objects.filter(student=self.s3).exists())

    # -- percentage maths --

    def save_pattern(self, student, pattern):
        today = timezone.localdate()
        for offset, status in enumerate(pattern):
            Attendance.objects.create(
                student=student, course=self.course, class_date=today - timedelta(days=offset + 10), status=status
            )

    def stats_for(self, student_number):
        self.sign_in(LECTURER_ID)
        rows = self.client.get(self.url()).context["rows"]
        return next(row["stats"] for row in rows if row["student"].student_number == student_number)

    def test_percentage_counts_present_and_late_over_present_late_absent(self):
        # P P L A -> (2 + 1) / 4 = 75%
        self.save_pattern(self.s1, "PPLA")
        stats = self.stats_for(S1)
        self.assertEqual(stats["percentage"], Decimal("75.00"))
        self.assertEqual((stats["present"], stats["late"], stats["absent"], stats["excused"]), (2, 1, 1, 0))

    def test_excused_is_left_out_of_the_percentage(self):
        # Excused classes are in neither the top nor the bottom of the fraction
        self.save_pattern(self.s1, "PPLA")
        before = self.stats_for(S1)["percentage"]
        today = timezone.localdate()
        for offset in range(3):
            Attendance.objects.create(
                student=self.s1, course=self.course, class_date=today - timedelta(days=100 + offset), status="E"
            )
        stats = self.stats_for(S1)
        self.assertEqual(stats["percentage"], before)
        self.assertEqual(stats["excused"], 3)
        self.assertEqual(stats["counted"], 4)

    def test_only_excused_sessions_give_no_percentage(self):
        self.save_pattern(self.s1, "EE")
        self.assertIsNone(self.stats_for(S1)["percentage"])

    def test_percentage_updates_after_saving_a_register(self):
        self.save_pattern(self.s1, "PPLA")  # 75%
        self.sign_in(LECTURER_ID)
        # Mark today absent for s1 -> (2 + 1) / 5 = 60%
        self.post_register(timezone.localdate(), s1="A", s2="P")
        stats = self.stats_for(S1)
        self.assertEqual(stats["percentage"], Decimal("60.00"))
        self.assertFalse(stats["meets_minimum"])
        # The new figure is also shown on the page
        self.assertContains(self.client.get(self.url()), "60.00%")
        # An excused absence next does not move it
        self.post_register(timezone.localdate() - timedelta(days=1), s1="E", s2="P")
        self.assertEqual(self.stats_for(S1)["percentage"], Decimal("60.00"))

    def test_eighty_percent_meets_the_sub_minimum(self):
        self.save_pattern(self.s1, "PPPPA")  # 4/5 = 80%
        stats = self.stats_for(S1)
        self.assertEqual(stats["percentage"], Decimal("80.00"))
        self.assertTrue(stats["meets_minimum"])


# ---------------------------------------------------------------------------
# export_marksheet_csv
# ---------------------------------------------------------------------------


class ExportMarksheetTests(LecturerPortalBase):
    def url(self, course=None):
        return reverse("lecturer_export_marksheet", args=[(course or self.course).course_code])

    def rows(self, response):
        return list(csv.reader(io.StringIO(response.content.decode("utf-8"))))

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_wrong_roles_and_other_lecturers_are_forbidden(self):
        for user_id in (S1, ADMIN_ID, OTHER_LECTURER_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(self.url()).status_code, 403, user_id)

    def test_missing_course_is_404_and_post_is_not_allowed(self):
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.get(reverse("lecturer_export_marksheet", args=["NOPE"])).status_code, 404)
        self.assertEqual(self.client.post(self.url()).status_code, 405)

    def test_response_is_a_csv_download(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertEqual(response["Content-Disposition"], 'attachment; filename="marksheet_CMPG111.csv"')

    def test_header_and_scores_and_weighted_final_mark(self):
        AssessmentMark.objects.create(student=self.s1, assessment=self.test_1, percentage=Decimal("60"))
        AssessmentMark.objects.create(student=self.s1, assessment=self.exam, percentage=Decimal("80"))
        AssessmentMark.objects.create(student=self.s2, assessment=self.test_1, percentage=Decimal("50"))
        self.sign_in(LECTURER_ID)
        rows = self.rows(self.client.get(self.url()))

        self.assertEqual(rows[0], ["Student ID", "Full Name", "Test 1", "Exam", "Final Calculated Mark"])
        # 60 * 40% + 80 * 60% = 72.00
        self.assertEqual(rows[1], [S1, "Alice Adams", "60.00", "80.00", "72.00"])
        # Only Test 1 is marked, so the final mark is re-scaled to that single assessment
        self.assertEqual(rows[2], [S2, "Bob Brown", "50.00", "", "50.00"])
        self.assertEqual(len(rows), 3)  # the student from the other course is not listed

    def test_student_with_no_marks_has_a_blank_final_mark(self):
        self.sign_in(LECTURER_ID)
        rows = self.rows(self.client.get(self.url()))
        self.assertEqual(rows[1], [S1, "Alice Adams", "", "", ""])

    def test_course_without_students_has_just_the_header(self):
        Enrollment.objects.filter(course=self.course).delete()
        self.sign_in(LECTURER_ID)
        rows = self.rows(self.client.get(self.url()))
        self.assertEqual(len(rows), 1)

    def test_formula_like_names_are_neutralised(self):
        self.s1.user.first_name = "=HYPERLINK(1)"
        self.s1.user.save()
        self.sign_in(LECTURER_ID)
        rows = self.rows(self.client.get(self.url()))
        self.assertTrue(rows[1][1].startswith("'="))
