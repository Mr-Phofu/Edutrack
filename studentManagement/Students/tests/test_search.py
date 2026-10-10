"""Tests for system-wide search with filters (FR09)."""

from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from Students.forms import SearchForm
from Students.models import Assessment, AssessmentMark, Attendance, Course, Enrollment
from Students.search import search_courses, search_lecturers, search_students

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

UNENROLLED_ID = "S2104950"


class SearchBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.lecturer.department = "FNAS"
        cls.lecturer.save(update_fields=["department"])
        cls.other_lecturer = make_lecturer(OTHER_LECTURER_ID)
        cls.other_lecturer.department = "FENG"
        cls.other_lecturer.save(update_fields=["department"])
        cls.s1 = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")
        cls.s2 = make_student(OTHER_STUDENT_ID, first_name="Bongani", last_name="Nkosi")
        cls.s_free = make_student(UNENROLLED_ID, first_name="Neo", last_name="Sithole")

        cls.course = Course.objects.create(
            course_code="CMPG111", course_name="Web Dev", credits=12, lecture=cls.lecturer
        )
        cls.other_course = Course.objects.create(
            course_code="CMPG999", course_name="Other", credits=12, lecture=cls.other_lecturer
        )
        Enrollment.objects.create(student=cls.s1, course=cls.course)
        Enrollment.objects.create(student=cls.s2, course=cls.other_course)

        cls.test_1 = Assessment.objects.create(course=cls.course, name="Test 1", weight=Decimal("100"))
        AssessmentMark.objects.create(student=cls.s1, assessment=cls.test_1, score=Decimal("80.00"))
        Attendance.objects.create(
            student=cls.s1, course=cls.course, class_date=date(2026, 3, 1), status=Attendance.STATUS_PRESENT
        )
        Attendance.objects.create(
            student=cls.s1, course=cls.course, class_date=date(2026, 3, 2), status=Attendance.STATUS_ABSENT
        )

    def url(self, name="admin_search"):
        return reverse(name)


class SearchAccessTests(SearchBase):
    def test_anonymous_users_are_sent_to_login(self):
        for name in ("admin_search", "lecturer_search"):
            response = self.client.get(self.url(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertTrue(response.url.startswith(reverse("login")), name)

    def test_students_are_forbidden(self):
        self.sign_in(STUDENT_ID)
        self.assertEqual(self.client.get(self.url("admin_search")).status_code, 403)
        self.assertEqual(self.client.get(self.url("lecturer_search")).status_code, 403)

    def test_admin_and_lecturer_can_open_search(self):
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.get(self.url("admin_search")).status_code, 200)
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.get(self.url("lecturer_search")).status_code, 200)


class SearchFormTests(TestCase):
    def test_range_bounds_must_be_in_order(self):
        form = SearchForm({"att_min": "80", "att_max": "40", "entity": "student"})
        self.assertFalse(form.is_valid())
        self.assertIn("att_max", form.errors)

        form = SearchForm({"mark_min": "90", "mark_max": "10", "entity": "student"})
        self.assertFalse(form.is_valid())
        self.assertIn("mark_max", form.errors)

    def test_invalid_percentages_are_rejected(self):
        form = SearchForm({"att_min": "not-a-number", "entity": "student"})
        self.assertFalse(form.is_valid())
        self.assertIn("att_min", form.errors)

        form = SearchForm({"mark_max": "150", "entity": "student"})
        self.assertFalse(form.is_valid())
        self.assertIn("mark_max", form.errors)

    def test_blank_entity_defaults_to_students(self):
        form = SearchForm({})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["entity"], "student")


class AdminSearchViewTests(SearchBase):
    def test_lists_students_and_can_filter_by_name(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url())
        self.assertEqual(response.status_code, 200)
        ids = [row["id"] for row in response.context["rows"]]
        self.assertIn(STUDENT_ID, ids)
        self.assertIn(OTHER_STUDENT_ID, ids)
        self.assertIn(UNENROLLED_ID, ids)

        response = self.client.get(self.url(), {"q": "Mokoena", "entity": "student"})
        ids = [row["id"] for row in response.context["rows"]]
        self.assertEqual(ids, [STUDENT_ID])
        self.assertContains(response, "Thandi")

    def test_enrolment_status_filter(self):
        self.sign_in(ADMIN_ID)
        enrolled = self.client.get(self.url(), {"entity": "student", "enrolment": "enrolled"})
        ids = [row["id"] for row in enrolled.context["rows"]]
        self.assertEqual(sorted(ids), sorted([STUDENT_ID, OTHER_STUDENT_ID]))

        free = self.client.get(self.url(), {"entity": "student", "enrolment": "not_enrolled"})
        ids = [row["id"] for row in free.context["rows"]]
        self.assertEqual(ids, [UNENROLLED_ID])

    def test_course_filter_limits_students(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url(), {"entity": "student", "course": "CMPG111"})
        ids = [row["id"] for row in response.context["rows"]]
        self.assertEqual(ids, [STUDENT_ID])

    def test_role_filter_hides_students_when_looking_for_lecturers(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url(), {"entity": "student", "role": "lecturer"})
        self.assertEqual(response.context["rows"], [])
        self.assertContains(response, "No records found.")

    def test_lecturer_and_course_entities(self):
        self.sign_in(ADMIN_ID)
        lecturers = self.client.get(self.url(), {"entity": "lecturer", "department": "FENG"})
        ids = [row["id"] for row in lecturers.context["rows"]]
        self.assertEqual(ids, [OTHER_LECTURER_ID])

        courses = self.client.get(self.url(), {"entity": "course", "q": "Web"})
        ids = [row["id"] for row in courses.context["rows"]]
        self.assertEqual(ids, ["CMPG111"])

    def test_attendance_and_mark_ranges(self):
        self.sign_in(ADMIN_ID)
        # s1 attendance is 50% (1 present, 1 absent); mark average is 80
        in_range = self.client.get(
            self.url(),
            {"entity": "student", "att_min": "40", "att_max": "60", "mark_min": "75", "mark_max": "85"},
        )
        ids = [row["id"] for row in in_range.context["rows"]]
        self.assertEqual(ids, [STUDENT_ID])

        missed = self.client.get(self.url(), {"entity": "student", "att_min": "90"})
        self.assertEqual([row["id"] for row in missed.context["rows"]], [])

    def test_invalid_filters_show_errors_and_do_not_search(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url(), {"entity": "student", "att_min": "nope"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(response.context["rows"], [])

    def test_empty_state_copy(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url(), {"entity": "student", "q": "zzzz-not-a-person"})
        self.assertContains(response, "No records found.")
        self.assertContains(response, 'id="filter-form"')
        self.assertContains(response, 'name="q"')
        self.assertContains(response, 'name="entity"')
        self.assertContains(response, 'name="course"')

    def test_pagination_keeps_filters(self):
        extras = []
        for index in range(21):
            extras.append(make_student(f"S{4300000 + index:07d}", first_name="Bulk", last_name=f"Person{index:03d}"))
        self.sign_in(ADMIN_ID)
        page1 = self.client.get(self.url(), {"entity": "student", "q": "Bulk"})
        self.assertEqual(len(page1.context["rows"]), 20)
        self.assertTrue(page1.context["page_obj"].has_next)
        page2 = self.client.get(self.url(), {"entity": "student", "q": "Bulk", "page": "2"})
        self.assertEqual(len(page2.context["rows"]), 1)
        self.assertIn("q=Bulk", page2.context["querystring"])


class LecturerSearchScopeTests(SearchBase):
    def test_lecturer_only_sees_own_course_students(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url("lecturer_search"), {"entity": "student"})
        ids = [row["id"] for row in response.context["rows"]]
        self.assertEqual(ids, [STUDENT_ID])
        self.assertNotIn(OTHER_STUDENT_ID, ids)
        self.assertNotIn(UNENROLLED_ID, ids)

    def test_lecturer_only_sees_own_courses(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url("lecturer_search"), {"entity": "course"})
        ids = [row["id"] for row in response.context["rows"]]
        self.assertEqual(ids, ["CMPG111"])

    def test_lecturer_cannot_filter_to_another_lecturers_course(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url("lecturer_search"), {"entity": "student", "course": "CMPG999"})
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(response.context["rows"], [])

    def test_lecturer_lecturer_entity_is_only_self(self):
        self.sign_in(LECTURER_ID)
        response = self.client.get(self.url("lecturer_search"), {"entity": "lecturer"})
        ids = [row["id"] for row in response.context["rows"]]
        self.assertEqual(ids, [LECTURER_ID])


class SearchQueryHelperTests(SearchBase):
    def test_helpers_match_the_view_scope(self):
        admin_students = list(search_students({}, self.admin.user).values_list("student_number", flat=True))
        self.assertEqual(sorted(admin_students), sorted([STUDENT_ID, OTHER_STUDENT_ID, UNENROLLED_ID]))

        lecturer_students = list(search_students({}, self.lecturer.user).values_list("student_number", flat=True))
        self.assertEqual(lecturer_students, [STUDENT_ID])

        courses = list(search_courses({}, self.lecturer.user).values_list("course_code", flat=True))
        self.assertEqual(courses, ["CMPG111"])

        lecturers = list(search_lecturers({"department": "FENG"}, self.admin.user).values_list("employee_id", flat=True))
        self.assertEqual(lecturers, [OTHER_LECTURER_ID])


class StudentDirectoryTests(SearchBase):
    def test_student_can_search_other_students(self):
        self.sign_in(STUDENT_ID)
        page = self.client.get(reverse("student_search"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, OTHER_STUDENT_ID)
        self.assertContains(page, 'name="q"')
        self.assertContains(page, 'name="course"')
        self.assertContains(page, 'name="enrollment_status"')
        self.assertNotContains(page, "Audit log")
        self.assertNotContains(page, reverse("admin_edit_user", args=[OTHER_STUDENT_ID]))

        filtered = self.client.get(reverse("student_search"), {"q": "Bongani"})
        ids = [row["id"] for row in filtered.context["rows"]]
        self.assertEqual(ids, [OTHER_STUDENT_ID])

        by_course = self.client.get(reverse("student_search"), {"course": "CMPG999"})
        self.assertEqual([row["id"] for row in by_course.context["rows"]], [OTHER_STUDENT_ID])

    def test_student_search_is_not_an_admin_page(self):
        self.sign_in(STUDENT_ID)
        self.assertEqual(self.client.get(reverse("admin_search")).status_code, 403)
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.get(reverse("student_search")).status_code, 403)
        self.sign_in(LECTURER_ID)
        self.assertEqual(self.client.get(reverse("student_search")).status_code, 403)
