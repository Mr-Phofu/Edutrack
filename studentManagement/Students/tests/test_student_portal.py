"""Tests for the student portal: academic transcript and module registration."""

from decimal import Decimal

from django.contrib.messages import get_messages
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from Students.models import Assessment, AssessmentMark, Attendance, Course, Enrollment
from Students.utils import (
    STANDING_DISTINCTION,
    STANDING_GOOD,
    STANDING_NO_RESULTS,
    STANDING_PROBATION,
    overall_standing,
)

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


def add_course(code, credits, lecturer=None, max_capacity=500):
    return Course.objects.create(
        course_code=code, course_name=f"Course {code}", credits=credits, lecture=lecturer, max_capacity=max_capacity
    )


def add_mark(student, course, percentage, name="Exam", weight="100"):
    """Give a student one mark in a course. A single assessment of weight 100 makes it the final mark."""
    assessment, _ = Assessment.objects.get_or_create(course=course, name=name, defaults={"weight": Decimal(weight)})
    return AssessmentMark.objects.create(student=student, assessment=assessment, percentage=Decimal(str(percentage)))


# ---------------------------------------------------------------------------
# Standing thresholds (pure function)
# ---------------------------------------------------------------------------


class OverallStandingTests(SimpleTestCase):
    def test_thresholds(self):
        self.assertEqual(overall_standing(Decimal("75")), STANDING_DISTINCTION)
        self.assertEqual(overall_standing(Decimal("74.99")), STANDING_GOOD)
        self.assertEqual(overall_standing(Decimal("50")), STANDING_GOOD)
        self.assertEqual(overall_standing(Decimal("49.99")), STANDING_PROBATION)
        self.assertEqual(overall_standing(Decimal("0")), STANDING_PROBATION)
        self.assertEqual(overall_standing(Decimal("100")), STANDING_DISTINCTION)

    def test_no_average_means_no_results_yet(self):
        self.assertEqual(overall_standing(None), STANDING_NO_RESULTS)

    def test_label_text(self):
        self.assertEqual(STANDING_DISTINCTION, "Distinction / Cum Laude")
        self.assertEqual(STANDING_GOOD, "Good Standing")
        self.assertEqual(STANDING_PROBATION, "Probation")


# ---------------------------------------------------------------------------
# academic_transcript
# ---------------------------------------------------------------------------


class AcademicTranscriptTests(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = make_student(STUDENT_ID, first_name="Sam", last_name="Student")
        cls.other_student = make_student(OTHER_STUDENT_ID)
        make_lecturer(LECTURER_ID)
        make_admin(ADMIN_ID)
        cls.url = reverse("student_transcript")

    def enrol(self, code, credits, mark=None, student=None):
        course = add_course(code, credits)
        Enrollment.objects.create(student=student or self.student, course=course)
        if mark is not None:
            add_mark(student or self.student, course, mark)
        return course

    def transcript(self):
        self.sign_in(STUDENT_ID)
        return self.client.get(self.url)

    # -- access --

    def test_anonymous_is_sent_to_login(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_other_roles_are_forbidden(self):
        for user_id in (LECTURER_ID, ADMIN_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(self.url).status_code, 403, user_id)

    # -- numbers --

    def test_weighted_average_credits_and_standing(self):
        # (80 * 12 + 50 * 6) / 18 = 70.00 -> Good Standing; both courses are passed
        self.enrol("AAA111", 12, mark=80)
        self.enrol("BBB111", 6, mark=50)
        response = self.transcript()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["average"], Decimal("70.00"))
        self.assertEqual(response.context["credits_completed"], 18)
        self.assertEqual(response.context["credits_registered"], 18)
        self.assertEqual(response.context["standing"], "Good Standing")

    def test_only_passed_courses_count_as_completed_credits(self):
        self.enrol("AAA111", 12, mark=60)
        self.enrol("BBB111", 8, mark=49.99)  # just below the pass mark
        self.enrol("CCC111", 10)  # no marks yet
        response = self.transcript()
        self.assertEqual(response.context["credits_completed"], 12)
        self.assertEqual(response.context["credits_registered"], 30)

    def test_pass_mark_boundary_is_50(self):
        self.enrol("AAA111", 12, mark=50)
        self.enrol("BBB111", 9, mark=49.99)
        response = self.transcript()
        self.assertEqual(response.context["credits_completed"], 12)

    def test_distinction_boundary_is_75(self):
        course = self.enrol("AAA111", 12, mark=75)
        self.assertEqual(self.transcript().context["standing"], "Distinction / Cum Laude")
        AssessmentMark.objects.update(percentage=Decimal("74.99"))
        self.assertEqual(self.transcript().context["standing"], "Good Standing")
        self.assertEqual(course.course_code, "AAA111")

    def test_probation_boundary_is_below_50(self):
        self.enrol("AAA111", 12, mark=49.99)
        response = self.transcript()
        self.assertEqual(response.context["standing"], "Probation")
        self.assertEqual(response.context["credits_completed"], 0)
        AssessmentMark.objects.update(percentage=Decimal("50"))
        self.assertEqual(self.transcript().context["standing"], "Good Standing")

    def test_no_marks_gives_no_results_state(self):
        self.enrol("AAA111", 12)
        response = self.transcript()
        self.assertIsNone(response.context["average"])
        self.assertEqual(response.context["standing"], "No Results Yet")
        self.assertEqual(response.context["credits_completed"], 0)

    def test_empty_state_with_no_courses(self):
        self.assertContains(self.transcript(), "No enrolled courses found.")

    def test_student_only_sees_own_courses(self):
        self.enrol("AAA111", 12, mark=90)
        self.enrol("ZZZ999", 12, mark=10, student=self.other_student)
        response = self.transcript()
        self.assertEqual([row["course_code"] for row in response.context["courses"]], ["AAA111"])
        self.assertNotContains(response, "ZZZ999")

    # -- template --

    def test_page_is_printable(self):
        self.enrol("AAA111", 12, mark=80)
        response = self.transcript()
        self.assertContains(response, "window.print()")
        self.assertContains(response, "Print Transcript")
        self.assertContains(response, "@media print")
        self.assertContains(response, "Distinction / Cum Laude")
        self.assertContains(response, STUDENT_ID)

    def test_sidebar_links_to_transcript_and_registration(self):
        response = self.transcript()
        self.assertContains(response, reverse("student_transcript"))
        self.assertContains(response, reverse("student_module_registration"))


# ---------------------------------------------------------------------------
# module_registration
# ---------------------------------------------------------------------------


class ModuleRegistrationTests(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.student = make_student(STUDENT_ID)
        cls.other_student = make_student(OTHER_STUDENT_ID)
        cls.third_student = make_student("42104940")
        cls.lecturer = make_lecturer(LECTURER_ID)
        make_admin(ADMIN_ID)
        cls.course = add_course("AAA111", 12, lecturer=cls.lecturer, max_capacity=2)
        cls.url = reverse("student_module_registration")

    def act(self, action, code="AAA111", follow=True):
        return self.client.post(self.url, {"action": action, "course_code": code}, follow=follow)

    def message_texts(self, response):
        return [str(message) for message in response.context["messages"]]

    # -- access --

    def test_anonymous_is_sent_to_login(self):
        for method in (self.client.get, self.client.post):
            response = method(self.url)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith(reverse("login")))

    def test_other_roles_are_forbidden(self):
        for user_id in (LECTURER_ID, ADMIN_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(self.url).status_code, 403, user_id)
            self.assertEqual(self.act("enroll", follow=False).status_code, 403, user_id)
        self.assertFalse(Enrollment.objects.exists())

    # -- listing --

    def test_page_lists_courses_with_post_forms_and_csrf(self):
        self.sign_in(STUDENT_ID)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AAA111")
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'value="enroll"')
        self.assertContains(response, "0 / 2")

    def test_enrolled_course_shows_drop_button(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        self.sign_in(STUDENT_ID)
        response = self.client.get(self.url)
        self.assertContains(response, 'value="drop"')
        self.assertContains(response, "Enrolled")

    def test_empty_state_when_there_are_no_courses(self):
        Course.objects.all().delete()
        self.sign_in(STUDENT_ID)
        self.assertContains(self.client.get(self.url), "No courses are available yet.")

    def test_get_never_changes_enrolments(self):
        self.sign_in(STUDENT_ID)
        self.client.get(self.url, {"action": "enroll", "course_code": "AAA111"})
        self.assertFalse(Enrollment.objects.exists())

    # -- enrol --

    def test_enroll_creates_one_enrollment_and_shows_a_message(self):
        self.sign_in(STUDENT_ID)
        response = self.act("enroll")
        self.assertRedirects(response, self.url)
        self.assertTrue(Enrollment.objects.filter(student=self.student, course=self.course).exists())
        self.assertIn("You are now enrolled in AAA111.", self.message_texts(response))

    def test_duplicate_enrollment_is_prevented(self):
        self.sign_in(STUDENT_ID)
        self.act("enroll")
        response = self.act("enroll")
        self.assertEqual(Enrollment.objects.filter(student=self.student, course=self.course).count(), 1)
        self.assertIn("You are already enrolled in AAA111.", self.message_texts(response))

    def test_capacity_limit_is_enforced(self):
        # Two seats: the third student is turned away
        Enrollment.objects.create(student=self.student, course=self.course)
        self.sign_in(OTHER_STUDENT_ID)
        self.act("enroll")
        self.assertEqual(self.course.courses_registerd.count(), 2)

        self.sign_in("42104940")
        response = self.act("enroll")
        self.assertEqual(self.course.courses_registerd.count(), 2)
        self.assertFalse(Enrollment.objects.filter(student=self.third_student).exists())
        self.assertIn("AAA111 is full (2 students).", self.message_texts(response))

    def test_last_seat_can_still_be_taken(self):
        Enrollment.objects.create(student=self.student, course=self.course)  # 1 of 2
        self.sign_in(OTHER_STUDENT_ID)
        self.act("enroll")
        self.assertTrue(Enrollment.objects.filter(student=self.other_student, course=self.course).exists())

    def test_a_seat_frees_up_after_a_drop(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        Enrollment.objects.create(student=self.other_student, course=self.course)
        self.sign_in(STUDENT_ID)
        self.act("drop")
        self.sign_in("42104940")
        self.act("enroll")
        self.assertTrue(Enrollment.objects.filter(student=self.third_student, course=self.course).exists())

    def test_full_course_shows_full_badge_and_disabled_button(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        Enrollment.objects.create(student=self.other_student, course=self.course)
        self.sign_in("42104940")
        response = self.client.get(self.url)
        self.assertContains(response, "Full")
        self.assertContains(response, "disabled")

    def test_unknown_course_and_bad_action_are_rejected(self):
        self.sign_in(STUDENT_ID)
        response = self.act("enroll", code="NOPE")
        self.assertIn("That course does not exist.", self.message_texts(response))
        response = self.act("explode")
        self.assertIn("Choose Enroll or Drop.", self.message_texts(response))
        self.assertFalse(Enrollment.objects.exists())

    # -- drop --

    def test_drop_removes_the_enrollment_and_its_attendance(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        Attendance.objects.create(student=self.student, course=self.course, class_date="2026-02-01", status="P")
        self.sign_in(STUDENT_ID)
        response = self.act("drop")
        self.assertFalse(Enrollment.objects.exists())
        self.assertFalse(Attendance.objects.exists())
        self.assertIn("You have dropped AAA111.", self.message_texts(response))

    def test_drop_when_not_enrolled_is_an_error(self):
        self.sign_in(STUDENT_ID)
        response = self.act("drop")
        self.assertIn("You are not enrolled in that course.", self.message_texts(response))

    def test_drop_is_blocked_once_marks_exist(self):
        Enrollment.objects.create(student=self.student, course=self.course)
        add_mark(self.student, self.course, 60)
        self.sign_in(STUDENT_ID)
        response = self.act("drop")
        self.assertTrue(Enrollment.objects.filter(student=self.student).exists())
        self.assertTrue(any("cannot be dropped" in text for text in self.message_texts(response)))

    def test_student_cannot_drop_someone_elses_enrollment(self):
        Enrollment.objects.create(student=self.other_student, course=self.course)
        self.sign_in(STUDENT_ID)
        self.act("drop")
        self.assertTrue(Enrollment.objects.filter(student=self.other_student).exists())

    def test_messages_are_stored_for_the_next_page(self):
        self.sign_in(STUDENT_ID)
        response = self.act("enroll", follow=False)
        self.assertEqual(len(list(get_messages(response.wsgi_request))), 1)
