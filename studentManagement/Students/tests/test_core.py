from decimal import Decimal
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from Students.models import (
    Admin,
    Assessment,
    AssessmentMark,
    Attendance,
    Course,
    DisciplinaryHistory,
    Enrollment,
    Lecture,
    Student,
    User,
)
from Students.utils import (
    achievement_level,
    calculate_conduct_score,
    conduct_status_for_score,
    describe_mark,
    is_valid_staff_id,
    is_valid_student_number,
    is_valid_user_id_for_role,
    attendance_percentage,
    attendance_summary,
    mark_outcome,
    parse_percentage,
    weighted_average,
)

from .helpers import DEFAULT_PASSWORD, PASSWORD, make_admin, make_lecturer, make_student

# The real templates are written by the front-end team, so tests use empty stand-ins
EMPTY_TEMPLATES = {
    name: ""
    for name in (
        "auth/login.html",
        "auth/landing.html",
        "analytics/dashboard.html",
        "grades/performance.html",
        "attendance/history.html",
        "teachers/list.html",
        "teachers/assign_course.html",
        "grades/entry_grid.html",
        "disciplinary/incident_form.html",
        "students/registration.html",
        "courses/catalog.html",
    )
}
TEST_TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "OPTIONS": {
            "loaders": [("django.template.loaders.locmem.Loader", EMPTY_TEMPLATES)],
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    }
]


# ---------------------------------------------------------------------------
# User ID scheme
# ---------------------------------------------------------------------------


class UserIdSchemeTests(TestCase):
    def test_student_ids_are_eight_digits_starting_with_4_or_5(self):
        self.assertTrue(is_valid_student_number("S2104938"))
        self.assertTrue(is_valid_student_number("S1234567"))
        self.assertFalse(is_valid_student_number("4210493"))  # too short
        self.assertFalse(is_valid_student_number("421049381"))  # too long (the old 9-digit shape)
        self.assertFalse(is_valid_student_number("L2104938"))  # wrong first digit
        self.assertFalse(is_valid_student_number("4210493a"))

    def test_staff_ids_are_eight_digits_starting_with_2_or_3(self):
        self.assertTrue(is_valid_staff_id("A0010001"))
        self.assertTrue(is_valid_staff_id("L0010002"))
        self.assertFalse(is_valid_staff_id("2001000"))
        self.assertFalse(is_valid_staff_id("200100011"))
        self.assertFalse(is_valid_staff_id("S2104938"))

    def test_role_and_id_must_match(self):
        self.assertTrue(is_valid_user_id_for_role("S2104938", "student"))
        self.assertTrue(is_valid_user_id_for_role("A0010001", "admin"))
        self.assertTrue(is_valid_user_id_for_role("L0010002", "lecturer"))
        self.assertFalse(is_valid_user_id_for_role("S2104938", "admin"))
        self.assertFalse(is_valid_user_id_for_role("S2104938", "lecturer"))
        self.assertFalse(is_valid_user_id_for_role("A0010001", "student"))

    def test_user_cannot_be_saved_with_mismatched_role(self):
        with self.assertRaises(ValidationError):
            User.objects.create_user(username="S2104938", password=PASSWORD, role=User.ROLE_ADMIN)
        with self.assertRaises(ValidationError):
            User.objects.create_user(username="A0010001", password=PASSWORD, role=User.ROLE_STUDENT)

    def test_profiles_reject_wrong_id_shape(self):
        user = User.objects.create_user(username="L0010002", password=PASSWORD, role=User.ROLE_LECTURER)
        with self.assertRaises(ValidationError):
            Student.objects.create(user=user, student_number="L0010002")

    def test_generated_ids_follow_the_rules(self):
        student = Student(user=User.objects.create_user(username="S0000001", role=User.ROLE_STUDENT))
        student.student_number = ""
        student.save()
        self.assertTrue(is_valid_student_number(student.student_number))
        lecturer = Lecture(user=User.objects.create_user(username="L0000001", role=User.ROLE_LECTURER))
        lecturer.employee_id = ""
        lecturer.save()
        self.assertTrue(is_valid_staff_id(lecturer.employee_id))


# ---------------------------------------------------------------------------
# South African marks, attendance and conduct
# ---------------------------------------------------------------------------


class AchievementLevelTests(TestCase):
    def test_level_boundaries(self):
        expected = {
            100: 7, 80: 7,
            79.99: 6, 70: 6,
            69.99: 5, 60: 5,
            59.99: 4, 50: 4,
            49.99: 3, 40: 3,
            39.99: 2, 30: 2,
            29.99: 1, 0: 1,
        }  # fmt: skip
        for percent, level in expected.items():
            self.assertEqual(achievement_level(percent), level, percent)

    def test_distinction_starts_at_75(self):
        self.assertEqual(mark_outcome(75), "Distinction")
        self.assertEqual(mark_outcome(74.99), "Pass")
        self.assertEqual(achievement_level(75), 6)  # distinction sits inside level 6 too
        self.assertTrue(describe_mark(75)["is_distinction"])
        self.assertFalse(describe_mark(74)["is_distinction"])

    def test_pass_supplementary_and_fail(self):
        self.assertEqual(mark_outcome(50), "Pass")
        self.assertEqual(mark_outcome(49.99), "Supplementary Exam")
        self.assertEqual(mark_outcome(40), "Supplementary Exam")
        self.assertEqual(mark_outcome(39.99), "Fail")
        self.assertTrue(describe_mark(50)["passed"])
        self.assertFalse(describe_mark(45)["passed"])

    def test_bad_values_are_rejected(self):
        for value in (-1, 101, "abc", None, "", float("nan")):
            self.assertIsNone(parse_percentage(value), value)
            self.assertIsNone(achievement_level(value), value)
        self.assertEqual(parse_percentage("75"), Decimal("75.00"))


class WeightedAverageTests(TestCase):
    def test_all_marked(self):
        self.assertEqual(weighted_average([(60, 40), (80, 60)]), Decimal("72.00"))

    def test_unmarked_weights_are_rescaled(self):
        # Only 50% of the course is marked, so those two marks make up the whole average
        pairs = [(68, 20), (82, 30), (None, 50)]
        self.assertEqual(weighted_average(pairs), Decimal("76.40"))

    def test_nothing_marked(self):
        self.assertIsNone(weighted_average([(None, 50), (None, 50)]))
        self.assertIsNone(weighted_average([]))

    def test_a_zero_mark_counts_as_marked(self):
        self.assertEqual(weighted_average([(0, 50), (100, 50)]), Decimal("50.00"))


class AttendanceTests(TestCase):
    def test_formula_ignores_excused(self):
        # (present + late) / (present + late + absent)
        self.assertEqual(attendance_percentage(6, 2, 2), Decimal("80.00"))
        self.assertIsNone(attendance_percentage(0, 0, 0))

    def test_summary_and_sub_minimum(self):
        student = make_student("S2104938")
        course = Course.objects.create(course_code="TST100", course_name="Test")
        pattern = "PPPPPPLLAA" + "EEE"  # 8 of 10 counted sessions attended, 3 excused
        for index, status in enumerate(pattern):
            Attendance.objects.create(student=student, course=course, class_date=f"2026-01-{index + 1:02d}", status=status)
        summary = attendance_summary(student.attendance.all())
        self.assertEqual(summary["percentage"], Decimal("80.00"))
        self.assertEqual(summary["excused"], 3)
        self.assertTrue(summary["meets_minimum"])

        Attendance.objects.filter(student=student, status="L").update(status="A")
        summary = attendance_summary(student.attendance.all())
        self.assertEqual(summary["percentage"], Decimal("60.00"))
        self.assertFalse(summary["meets_minimum"])

    def test_no_sessions_means_no_percentage(self):
        student = make_student("S2104938")
        summary = attendance_summary(student.attendance.all())
        self.assertIsNone(summary["percentage"])
        self.assertIsNone(summary["meets_minimum"])


class ConductTests(TestCase):
    def test_starts_at_100(self):
        self.assertEqual(calculate_conduct_score([]), 100)

    def test_score_is_bounded(self):
        self.assertEqual(calculate_conduct_score([-60, -60]), 0)
        self.assertEqual(calculate_conduct_score([20]), 100)
        # Merits cannot be stored up above 100 to cancel later demerits
        self.assertEqual(calculate_conduct_score([50, -10]), 90)

    def test_status_bands(self):
        self.assertEqual(conduct_status_for_score(100), "Good Standing")
        self.assertEqual(conduct_status_for_score(80), "Good Standing")
        self.assertEqual(conduct_status_for_score(79), "Fair")
        self.assertEqual(conduct_status_for_score(60), "Fair")
        self.assertEqual(conduct_status_for_score(59), "At Risk")
        self.assertEqual(conduct_status_for_score(0), "At Risk")


# ---------------------------------------------------------------------------
# Decorators and auth views
# ---------------------------------------------------------------------------


@override_settings(TEMPLATES=TEST_TEMPLATES)
class AccessControlTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("A0010001")
        cls.lecturer = make_lecturer("L0010002")
        cls.student = make_student("S2104938")

    def test_anonymous_users_go_to_login(self):
        for name in ("student_dashboard", "lecturer_roster", "admin_dashboard", "student_grades", "course_list"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertTrue(response.url.startswith(reverse("login")), name)

    def test_anonymous_home_shows_landing_not_login(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(reverse("home")).status_code, 200)

    def test_authenticated_home_goes_to_dashboard(self):
        self.client.login(username="S2104938", password=PASSWORD)
        self.assertRedirects(
            self.client.get("/"), reverse("dashboard_redirect"), fetch_redirect_response=False
        )

    def test_wrong_role_gets_403(self):
        cases = {
            "S2104938": ["lecturer_roster", "admin_dashboard", "lecturer_mark_entry", "course_list"],
            "L0010002": ["student_dashboard", "admin_dashboard", "student_grades", "admin_create_user"],
            "A0010001": ["student_dashboard", "lecturer_roster", "lecturer_conduct"],
        }
        for user_id, urls in cases.items():
            self.client.login(username=user_id, password=PASSWORD)
            for name in urls:
                self.assertEqual(self.client.get(reverse(name)).status_code, 403, (user_id, name))
            self.client.logout()

    def test_right_role_gets_through(self):
        self.client.login(username="S2104938", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("student_dashboard")).status_code, 200)
        self.client.login(username="L0010002", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("lecturer_roster")).status_code, 200)
        self.client.login(username="A0010001", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("admin_dashboard")).status_code, 200)

    def test_login_redirects_by_role(self):
        expected = {
            "S2104938": "student_dashboard",
            "L0010002": "lecturer_roster",
            "A0010001": "admin_dashboard",
        }
        for user_id, view_name in expected.items():
            response = self.client.post(reverse("login"), {"username": user_id, "password": PASSWORD})
            self.assertRedirects(response, reverse("dashboard_redirect"), fetch_redirect_response=False)
            self.assertRedirects(
                self.client.get(reverse("dashboard_redirect")), reverse(view_name), fetch_redirect_response=False
            )
            self.client.post(reverse("logout"))

    def test_bad_login_stays_on_login_page(self):
        response = self.client.post(reverse("login"), {"username": "S2104938", "password": "wrong"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["form"].is_valid())
        self.assertIn("password or user id is incorrect", response.context["form"].non_field_errors())
        response = self.client.post(reverse("login"), {"username": "abc", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertIn("password or user id is incorrect", response.context["form"].non_field_errors())
        self.assertNotIn("username", response.context["form"].errors)

    def test_login_does_not_follow_outside_next_urls(self):
        response = self.client.post(
            reverse("login") + "?next=https://evil.example/", {"username": "S2104938", "password": PASSWORD}
        )
        self.assertRedirects(response, reverse("dashboard_redirect"), fetch_redirect_response=False)

    def test_logout_needs_post(self):
        self.client.login(username="S2104938", password=PASSWORD)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)
        self.assertEqual(self.client.get(reverse("student_dashboard")).status_code, 302)

    def test_account_without_role_is_signed_out(self):
        User.objects.create_superuser(username="boss", password=PASSWORD)
        self.client.login(username="boss", password=PASSWORD)
        response = self.client.get(reverse("dashboard_redirect"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)


# ---------------------------------------------------------------------------
# Student, lecturer and admin views
# ---------------------------------------------------------------------------


@override_settings(TEMPLATES=TEST_TEMPLATES)
class RoleViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin("A0010001")
        cls.lecturer = make_lecturer("L0010002")
        cls.other_lecturer = make_lecturer("L0010003")
        cls.student = make_student("S2104938")
        cls.other_student = make_student("S2104939")

        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web", credits=12, lecture=cls.lecturer
        )
        cls.other_course = Course.objects.create(
            course_code="CMPG999", course_name="Other", credits=12, lecture=cls.other_lecturer
        )
        Enrollment.objects.create(student=cls.student, course=cls.course)
        Enrollment.objects.create(student=cls.other_student, course=cls.other_course)

        cls.test_1 = Assessment.objects.create(course=cls.course, name="Test 1", weight=Decimal("20"))
        cls.exam = Assessment.objects.create(course=cls.course, name="Exam", weight=Decimal("80"))
        cls.other_assessment = Assessment.objects.create(course=cls.other_course, name="Test", weight=Decimal("100"))
        AssessmentMark.objects.create(student=cls.student, assessment=cls.test_1, score=Decimal("60"))

    # -- student --

    def test_student_dashboard_data(self):
        self.client.login(username="S2104938", password=PASSWORD)
        response = self.client.get(reverse("student_dashboard"))
        data = response.context["chart_data"]
        self.assertEqual(data["labels"], ["CMPG111"])
        # The exam is unmarked, so the final mark is just the 60% from Test 1
        self.assertEqual(data["final_marks"], [60.0])
        self.assertEqual(data["levels"], [5])
        self.assertEqual(data["courses"][0]["outcome"], "Pass")
        self.assertEqual(data["conduct"], {"score": 100, "status": "Good Standing"})

    def test_student_json_endpoint(self):
        self.client.login(username="S2104938", password=PASSWORD)
        response = self.client.get(reverse("student_performance_json"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["student_number"], "S2104938")
        self.assertEqual(response.json()["courses"][0]["assessments"][0]["score"], 60.0)

    def test_student_only_sees_own_courses(self):
        self.client.login(username="S2104939", password=PASSWORD)
        data = self.client.get(reverse("student_dashboard")).context["chart_data"]
        self.assertEqual(data["labels"], ["CMPG999"])

    # -- lecturer --

    def test_roster_only_shows_own_courses(self):
        self.client.login(username="L0010002", password=PASSWORD)
        roster = self.client.get(reverse("lecturer_roster")).context["roster"]
        self.assertEqual([row["student"].student_number for row in roster], ["S2104938"])
        # A course that belongs to another lecturer gives an empty list, not their data
        response = self.client.get(reverse("lecturer_roster"), {"course": "CMPG999"})
        self.assertEqual(response.context["selected_course"], None)

    def test_lecturer_can_enter_mark(self):
        self.client.login(username="L0010002", password=PASSWORD)
        response = self.client.post(
            reverse("lecturer_mark_entry"),
            {"student_number": "S2104938", "assessment": self.exam.pk, "score": "80"},
        )
        self.assertRedirects(response, reverse("lecturer_mark_entry"), fetch_redirect_response=False)
        mark = AssessmentMark.objects.get(student=self.student, assessment=self.exam)
        self.assertEqual(mark.score, Decimal("80.00"))
        self.assertEqual(mark.recorded_by, self.lecturer)
        # Updating the same mark changes it instead of adding a second one
        self.client.post(
            reverse("lecturer_mark_entry"),
            {"student_number": "S2104938", "assessment": self.exam.pk, "score": "85"},
        )
        self.assertEqual(AssessmentMark.objects.filter(student=self.student, assessment=self.exam).count(), 1)

    def test_lecturer_cannot_mark_other_lecturers_course(self):
        self.client.login(username="L0010002", password=PASSWORD)
        response = self.client.post(
            reverse("lecturer_mark_entry"),
            {"student_number": "S2104939", "assessment": self.other_assessment.pk, "score": "50"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("assessment", response.context["mark_form"].errors)
        self.assertFalse(AssessmentMark.objects.filter(student=self.other_student).exists())

    def test_mark_must_be_a_percentage_and_student_enrolled(self):
        self.client.login(username="L0010002", password=PASSWORD)
        for percentage in ("101", "-5", "abc"):
            self.client.post(
                reverse("lecturer_mark_entry"),
                {"student_number": "S2104938", "assessment": self.exam.pk, "score": percentage},
            )
        self.client.post(
            reverse("lecturer_mark_entry"),
            {"student_number": "S2104939", "assessment": self.exam.pk, "score": "50"},
        )
        self.assertFalse(AssessmentMark.objects.filter(assessment=self.exam).exists())

    def test_assessment_weights_cannot_pass_100(self):
        self.client.login(username="L0010002", password=PASSWORD)
        response = self.client.post(
            reverse("lecturer_assessment_create"),
            {"course": "CMPG111", "name": "Extra", "weight": "10"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("weight", response.context["assessment_form"].errors)
        response = self.client.post(
            reverse("lecturer_assessment_create"),
            {"course": "CMPG999", "name": "Sneaky", "weight": "5"},
        )
        self.assertIn("course", response.context["assessment_form"].errors)

    def test_conduct_logging_is_limited_to_own_students(self):
        self.client.login(username="L0010002", password=PASSWORD)
        self.client.post(
            reverse("lecturer_conduct"),
            {"student_number": "S2104938", "points": "-30", "description": "Cheating warning"},
        )
        self.assertEqual(DisciplinaryHistory.objects.filter(student=self.student).count(), 1)
        self.assertEqual(DisciplinaryHistory.objects.get().logged_by, self.lecturer)

        self.client.post(
            reverse("lecturer_conduct"),
            {"student_number": "S2104939", "points": "-30", "description": "Not my student"},
        )
        self.assertFalse(DisciplinaryHistory.objects.filter(student=self.other_student).exists())

        self.client.login(username="S2104938", password=PASSWORD)
        conduct = self.client.get(reverse("student_dashboard")).context["conduct"]
        self.assertEqual(conduct, {"score": 70, "status": "Fair"})

    # -- admin --

    def test_admin_create_user_enforces_id_rules(self):
        self.client.login(username="A0010001", password=PASSWORD)
        url = reverse("admin_create_user")
        base = {"first_name": "A", "last_name": "B", "password": "Str0ng-Pass-99"}

        bad = self.client.post(url, {**base, "role": "admin", "user_id": "S2104938"})
        self.assertIn("user_id", bad.context["form"].errors)
        bad = self.client.post(url, {**base, "role": "student", "user_id": "L0010009"})
        self.assertIn("user_id", bad.context["form"].errors)
        self.assertFalse(User.objects.filter(username__in=["L0010009"]).exists())

        good = self.client.post(url, {**base, "role": "student", "user_id": "S1234567"})
        self.assertRedirects(good, reverse("admin_dashboard"), fetch_redirect_response=False)
        self.assertTrue(Student.objects.filter(student_number="S1234567").exists())
        good = self.client.post(url, {**base, "role": "lecturer", "user_id": "L0010010", "department": "FENG"})
        self.assertEqual(Lecture.objects.get(employee_id="L0010010").department, "FENG")
        good = self.client.post(url, {**base, "role": "admin", "user_id": "A0010011"})
        self.assertTrue(Admin.objects.filter(employee_id="A0010011").exists())

    def test_admin_allocates_course(self):
        self.client.login(username="A0010001", password=PASSWORD)
        newcomer = make_student("S2104940")
        self.client.post(
            reverse("admin_allocate_course"),
            {"course": "CMPG999", "lecturer": "L0010002", "student": newcomer.pk},
        )
        self.other_course.refresh_from_db()
        self.assertEqual(self.other_course.lecture, self.lecturer)
        self.assertTrue(Enrollment.objects.filter(student=newcomer, course=self.other_course).exists())

    def test_admin_create_course(self):
        self.client.login(username="A0010001", password=PASSWORD)
        self.client.post(
            reverse("admin_create_course"),
            {"course_code": " abcd101 ", "course_name": "New", "credits": 8, "max_capacity": 30},
        )
        self.assertTrue(Course.objects.filter(course_code="ABCD101").exists())

    def test_delete_course_is_post_only_and_admin_only(self):
        url = reverse("admin_delete_course", args=["CMPG111"])
        self.assertEqual(self.client.post(url).status_code, 302)  # not signed in
        self.client.login(username="L0010002", password=PASSWORD)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.login(username="A0010001", password=PASSWORD)
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertTrue(Course.objects.filter(course_code="CMPG111").exists())

    def test_delete_course_with_students_needs_confirmation(self):
        Attendance.objects.create(student=self.student, course=self.course, class_date="2026-02-01", status="P")
        url = reverse("admin_delete_course", args=["CMPG111"])
        self.client.login(username="A0010001", password=PASSWORD)

        for extra in ({}, {"confirm": "no"}, {"confirm": "YES"}):
            self.client.post(url, extra)
            self.assertTrue(Course.objects.filter(course_code="CMPG111").exists(), extra)
            self.assertEqual(AssessmentMark.objects.count(), 1)

        response = self.client.post(url, {"confirm": "yes"})
        self.assertRedirects(response, reverse("course_list"), fetch_redirect_response=False)
        self.assertFalse(Course.objects.filter(course_code="CMPG111").exists())
        self.assertEqual(AssessmentMark.objects.count(), 0)
        self.assertEqual(Attendance.objects.count(), 0)
        self.assertEqual(Enrollment.objects.filter(student=self.student).count(), 0)
        # Other courses and the student account are untouched
        self.assertTrue(Course.objects.filter(course_code="CMPG999").exists())
        self.assertTrue(Student.objects.filter(student_number="S2104938").exists())

    def test_delete_empty_course_needs_no_confirmation(self):
        Course.objects.create(course_code="EMPTY100", course_name="Empty")
        self.client.login(username="A0010001", password=PASSWORD)
        self.client.post(reverse("admin_delete_course", args=["EMPTY100"]))
        self.assertFalse(Course.objects.filter(course_code="EMPTY100").exists())

    def test_delete_missing_course_is_404(self):
        self.client.login(username="A0010001", password=PASSWORD)
        self.assertEqual(self.client.post(reverse("admin_delete_course", args=["NOPE"])).status_code, 404)


# ---------------------------------------------------------------------------
# Demo seeder
# ---------------------------------------------------------------------------


class SeedDemoTests(TestCase):
    def run_seed(self, *args):
        call_command("seed_demo", *args, stdout=StringIO())

    def test_creates_demo_accounts(self):
        self.run_seed()
        expected = {
            "A0010001": ("admin@edutrack.ac.za", "admin"),
            "L0010002": ("lecturer@edutrack.ac.za", "lecturer"),
            "S2104938": ("S2104938@edutrack.ac.za", "student"),
        }
        for user_id, (email, role) in expected.items():
            user = User.objects.get(username=user_id)
            self.assertEqual((user.email, user.role), (email, role))
            self.assertTrue(user.check_password(DEFAULT_PASSWORD))
        self.assertTrue(Admin.objects.filter(employee_id="A0010001").exists())
        self.assertTrue(Lecture.objects.filter(employee_id="L0010002").exists())
        self.assertTrue(Student.objects.filter(student_number="S2104938").exists())

    def test_old_nine_digit_demo_student_is_removed(self):
        # A database seeded before the 8-digit rule still holds the old demo student
        User.objects.bulk_create([User(username="421049381", role=User.ROLE_STUDENT)])
        self.run_seed()
        self.assertFalse(User.objects.filter(username="421049381").exists())
        self.assertTrue(User.objects.filter(username="S2104938").exists())

    def test_demo_accounts_must_change_the_default_password(self):
        self.run_seed()
        self.client.login(username="S2104938", password=DEFAULT_PASSWORD)
        response = self.client.get(reverse("student_dashboard"))
        self.assertRedirects(response, reverse("force_password_change"), fetch_redirect_response=False)

    def test_running_twice_does_not_duplicate(self):
        self.run_seed()
        counts = (User.objects.count(), Course.objects.count(), AssessmentMark.objects.count(), Attendance.objects.count(), DisciplinaryHistory.objects.count())
        self.run_seed()
        self.assertEqual(
            counts,
            (User.objects.count(), Course.objects.count(), AssessmentMark.objects.count(), Attendance.objects.count(), DisciplinaryHistory.objects.count()),
        )

    def test_reset_wipes_demo_data_but_keeps_other_data(self):
        self.run_seed()
        real_student = make_student("S1234567")
        real_course = Course.objects.create(course_code="REAL100", course_name="Real")
        Enrollment.objects.create(student=real_student, course=real_course)

        demo_student = User.objects.get(username="S2104938")
        demo_student.set_password("changed-password-1")
        demo_student.save()
        DisciplinaryHistory.objects.create(student=Student.objects.get(pk="S2104938"), description="Extra", points=-5)

        self.run_seed("--reset")
        self.assertTrue(User.objects.get(username="S2104938").check_password(DEFAULT_PASSWORD))
        self.assertFalse(DisciplinaryHistory.objects.filter(description="Extra").exists())
        self.assertTrue(Student.objects.filter(student_number="S1234567").exists())
        self.assertTrue(Enrollment.objects.filter(course=real_course).exists())
        self.assertEqual(Course.objects.filter(course_code__startswith="DEMO").count(), 2)

    def test_demo_data_shows_rescaled_mark(self):
        from Students.utils import course_mark_summary

        self.run_seed()
        student = Student.objects.get(pk="S2104938")
        summary = course_mark_summary(student, Course.objects.get(course_code="DEMO111"))
        self.assertEqual(summary["final_mark"], Decimal("76.40"))
        self.assertEqual(summary["level"], 6)
        self.assertTrue(summary["is_distinction"])


# ---------------------------------------------------------------------------
# Real templates (the project's own templates/, not the empty stand-ins above)
# ---------------------------------------------------------------------------


class RealTemplateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        # The demo accounts start with the default password, which the middleware would redirect.
        # These tests are about the pages themselves, so give the accounts their own password first.
        for user in User.objects.all():
            user.set_password(PASSWORD)
            user.save()

    def sign_in(self, user_id):
        self.assertTrue(self.client.login(username=user_id, password=PASSWORD))

    def test_login_page_renders_with_csrf_and_form_fields(self):
        response = self.client.get(reverse("login"))
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')

    def test_wrong_role_sees_branded_403_page(self):
        self.sign_in("S2104938")
        response = self.client.get(reverse("admin_dashboard"))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Access denied", status_code=403)
        self.assertContains(response, "EduTrack", status_code=403)

    def test_anonymous_root_renders_landing_not_login(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Every school process, in one place.")
        self.assertContains(response, reverse("login"))
        self.assertContains(response, ">Sign in</a>")
        self.assertEqual(response.content.decode().lower().count(">sign in</a>"), 1)
        self.assertNotContains(response, 'name="username"')

    def test_every_page_renders_for_its_role(self):
        pages = {
            "S2104938": ["student_dashboard", "student_search", "student_grades", "attendance_list", "student_report"],
            "L0010002": ["lecturer_roster", "lecturer_assessment_create", "lecturer_mark_entry", "lecturer_conduct"],
            "A0010001": ["admin_dashboard", "course_list", "admin_create_user", "admin_allocate_course"],
        }
        for user_id, names in pages.items():
            self.sign_in(user_id)
            for name in names:
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200, name)
                # The shared layout carries the sign-out confirmation modal on every page
                self.assertContains(response, "Are you sure you want to sign out?", msg_prefix=name)
                self.assertContains(response, 'action="%s"' % reverse("logout"), msg_prefix=name)
                self.assertContains(response, 'name="csrfmiddlewaretoken"', msg_prefix=name)
            self.client.logout()

    def test_sign_out_modal_form_logs_out_via_post(self):
        self.sign_in("S2104938")
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)

    def test_course_cards_have_post_delete_form_with_confirm_prompt(self):
        self.sign_in("A0010001")
        response = self.client.get(reverse("course_list"))
        delete_url = reverse("admin_delete_course", args=["DEMO111"])
        self.assertContains(response, 'action="%s"' % delete_url)
        self.assertContains(response, "Are you sure you want to delete this course")
        self.assertContains(response, 'id="delete-course-DEMO111"')
        self.assertNotContains(response, "return confirm(")
        self.assertContains(response, "Delete Course")

    def test_deleting_course_from_the_page_cascades_marks_and_attendance(self):
        self.sign_in("A0010001")
        self.assertTrue(AssessmentMark.objects.filter(assessment__course_id="DEMO111").exists())
        self.assertTrue(Attendance.objects.filter(course_id="DEMO111").exists())
        # This is exactly what the card's form posts (hidden confirm=yes after the browser prompt)
        response = self.client.post(reverse("admin_delete_course", args=["DEMO111"]), {"confirm": "yes"}, follow=True)
        self.assertRedirects(response, reverse("course_list"))
        self.assertContains(response, "Deleted DEMO111")
        self.assertFalse(Course.objects.filter(course_code="DEMO111").exists())
        self.assertFalse(AssessmentMark.objects.filter(assessment__course_id="DEMO111").exists())
        self.assertFalse(Attendance.objects.filter(course_id="DEMO111").exists())
        self.assertTrue(Course.objects.filter(course_code="DEMO121").exists())

    def test_deleting_a_course_cascades_at_database_level_too(self):
        # Even without the view's own clean-up, the foreign keys cascade
        Course.objects.get(course_code="DEMO121").delete()
        self.assertFalse(AssessmentMark.objects.filter(assessment__course_id="DEMO121").exists())
        self.assertFalse(Attendance.objects.filter(course_id="DEMO121").exists())
        self.assertFalse(Enrollment.objects.filter(course_id="DEMO121").exists())

    def test_empty_states(self):
        make_student("S2104941")
        self.sign_in("S2104941")
        for name in ("student_dashboard", "student_report"):
            self.assertContains(self.client.get(reverse(name)), "No enrolled courses found.", msg_prefix=name)
        for name in ("student_grades", "attendance_list"):
            self.assertContains(self.client.get(reverse(name)), "No records yet.", msg_prefix=name)
        self.client.logout()

        self.sign_in("A0010001")
        Course.objects.all().delete()
        self.assertContains(self.client.get(reverse("course_list")), "No records yet.")

    def test_student_report_context_and_markup(self):
        self.sign_in("S2104938")
        response = self.client.get(reverse("student_report"))
        self.assertContains(response, 'id="report-container"')
        self.assertContains(response, "Export to PDF")
        self.assertContains(response, "html2pdf")
        self.assertContains(response, "chart.js")
        self.assertEqual(response.context["courses_json"], '["DEMO111", "DEMO121"]')
        self.assertEqual(response.context["scores_json"], "[76.4, 49.2]")
        rows = {row["course_code"]: row for row in response.context["report_rows"]}
        self.assertEqual(rows["DEMO111"]["level"], 6)
        self.assertFalse(rows["DEMO111"]["is_distinction"])  # the report badge starts at 80%
        self.assertEqual(rows["DEMO121"]["level"], 3)
        self.assertEqual(response.context["conduct"]["status"], "Fair")
        self.assertIsNotNone(response.context["attendance_stats"]["percentage"])
        # All seven achievement levels are listed
        self.assertEqual([level for level, _ in response.context["level_legend"]], [7, 6, 5, 4, 3, 2, 1])

    def test_report_distinction_badge_starts_at_80(self):
        student = Student.objects.get(pk="S2104938")
        course = Course.objects.get(course_code="DEMO111")
        # Replace the demo marks with a single 80% and then a 79.99% mark
        AssessmentMark.objects.filter(student=student, assessment__course=course).delete()
        Assessment.objects.filter(course=course).exclude(name="Test 1").delete()
        test_1 = Assessment.objects.get(course=course, name="Test 1")
        mark = AssessmentMark.objects.create(student=student, assessment=test_1, score=Decimal("80"))
        self.sign_in("S2104938")
        row = self.client.get(reverse("student_report")).context["report_rows"][0]
        self.assertTrue(row["is_distinction"])
        self.assertEqual(row["level"], 7)
        mark.score = Decimal("79.99")
        mark.save()
        row = self.client.get(reverse("student_report")).context["report_rows"][0]
        self.assertFalse(row["is_distinction"])
        self.assertEqual(row["level"], 6)

    def test_report_json_cannot_break_out_of_the_script_tag(self):
        Course.objects.create(course_code="X</script>", course_name="Bad")
        Enrollment.objects.create(student=Student.objects.get(pk="S2104938"), course=Course.objects.get(pk="X</script>"))
        self.sign_in("S2104938")
        response = self.client.get(reverse("student_report"))
        self.assertNotIn("X</script>", response.content.decode())
        self.assertIn("\\u003c/script\\u003e", response.context["courses_json"])

    def test_student_report_is_students_only(self):
        self.sign_in("L0010002")
        self.assertEqual(self.client.get(reverse("student_report")).status_code, 403)

    def test_no_react_left_in_templates_or_static_files(self):
        from pathlib import Path

        from django.conf import settings

        root = Path(settings.BASE_DIR) / "edutrack"
        for path in root.rglob("*"):
            if path.suffix in (".html", ".js", ".css"):
                text = path.read_text(encoding="utf-8").lower()
                for word in ("react", "babel", "jsx"):
                    self.assertNotIn(word, text, f"{word} found in {path}")
