"""Tests for admin account management: list, edit, deactivate, delete and password reset."""

from django.test import TestCase
from django.urls import reverse

from Students.forms import EditUserForm
from Students.models import Admin, Assessment, AssessmentMark, Course, Enrollment, Lecture, Student, User
from Students.utils import DEFAULT_PASSWORD

from .helpers import (
    ADMIN_ID,
    LECTURER_ID,
    OTHER_LECTURER_ID,
    OTHER_STUDENT_ID,
    PASSWORD,
    STUDENT_ID,
    LoggedInMixin,
    make_admin,
    make_lecturer,
    make_student,
)

SECOND_ADMIN_ID = "20010009"


class UserManagementBase(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        cls.lecturer = make_lecturer(LECTURER_ID)
        cls.student = make_student(STUDENT_ID, first_name="Thandi", last_name="Mokoena")

    def url(self, name, *args):
        return reverse(name, args=args)


class AccessTests(UserManagementBase):
    def urls(self):
        return [
            ("get", self.url("admin_user_list")),
            ("get", self.url("admin_edit_user", STUDENT_ID)),
            ("post", self.url("admin_edit_user", STUDENT_ID)),
            ("post", self.url("admin_toggle_active", STUDENT_ID)),
            ("post", self.url("admin_delete_user", STUDENT_ID)),
            ("post", self.url("admin_reset_password", STUDENT_ID)),
        ]

    def test_anonymous_users_are_sent_to_login(self):
        for method, url in self.urls():
            response = getattr(self.client, method)(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response.url.startswith(reverse("login")), url)

    def test_students_and_lecturers_are_forbidden(self):
        for user_id in (STUDENT_ID, LECTURER_ID):
            self.sign_in(user_id)
            for method, url in self.urls():
                self.assertEqual(getattr(self.client, method)(url).status_code, 403, (user_id, url))
        # Nothing was changed by the forbidden requests
        self.assertTrue(User.objects.get(username=STUDENT_ID).is_active)
        self.assertTrue(User.objects.get(username=STUDENT_ID).check_password(PASSWORD))

    def test_state_changes_reject_get(self):
        self.sign_in(ADMIN_ID)
        for name in ("admin_toggle_active", "admin_delete_user", "admin_reset_password"):
            self.assertEqual(self.client.get(self.url(name, STUDENT_ID)).status_code, 405, name)

    def test_unknown_user_is_a_404(self):
        self.sign_in(ADMIN_ID)
        self.assertEqual(self.client.get(self.url("admin_edit_user", "49999999")).status_code, 404)
        self.assertEqual(self.client.post(self.url("admin_delete_user", "49999999")).status_code, 404)


class UserListTests(UserManagementBase):
    def test_lists_every_account(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url("admin_user_list"))
        self.assertEqual(response.status_code, 200)
        usernames = [row["user"].username for row in response.context["rows"]]
        self.assertEqual(sorted(usernames), sorted([ADMIN_ID, LECTURER_ID, STUDENT_ID]))
        self.assertContains(response, 'name="csrfmiddlewaretoken"')

    def test_filter_by_role(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url("admin_user_list"), {"role": "student"})
        self.assertEqual([row["user"].username for row in response.context["rows"]], [STUDENT_ID])
        response = self.client.get(self.url("admin_user_list"), {"role": "lecturer"})
        self.assertEqual([row["user"].username for row in response.context["rows"]], [LECTURER_ID])

    def test_unknown_role_filter_is_ignored(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url("admin_user_list"), {"role": "wizard"})
        self.assertEqual(len(response.context["rows"]), 3)

    def test_search_by_name_id_and_email(self):
        self.sign_in(ADMIN_ID)
        for text in ("Thandi", "mokoena", STUDENT_ID, STUDENT_ID[:5]):
            response = self.client.get(self.url("admin_user_list"), {"q": text})
            self.assertEqual([row["user"].username for row in response.context["rows"]], [STUDENT_ID], text)
        response = self.client.get(self.url("admin_user_list"), {"q": "nobody-like-this"})
        self.assertEqual(len(response.context["rows"]), 0)
        self.assertContains(response, "No accounts found.")

    def test_filter_by_status(self):
        User.objects.filter(username=STUDENT_ID).update(is_active=False)
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url("admin_user_list"), {"status": "inactive"})
        self.assertEqual([row["user"].username for row in response.context["rows"]], [STUDENT_ID])
        response = self.client.get(self.url("admin_user_list"), {"status": "active"})
        self.assertNotIn(STUDENT_ID, [row["user"].username for row in response.context["rows"]])

    def test_pagination_keeps_filters(self):
        for number in range(45000000, 45000030):
            make_student(str(number))
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url("admin_user_list"), {"role": "student"})
        self.assertEqual(len(response.context["rows"]), 20)
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 2)
        self.assertContains(response, "role=student&amp;page=2")
        page_two = self.client.get(self.url("admin_user_list"), {"role": "student", "page": 2})
        self.assertEqual(len(page_two.context["rows"]), 11)
        # A page number past the end falls back to the last page instead of failing
        self.assertEqual(self.client.get(self.url("admin_user_list"), {"page": 999}).status_code, 200)

    def test_your_own_row_has_no_deactivate_or_delete(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url("admin_user_list"), {"role": "admin"})
        self.assertTrue(response.context["rows"][0]["is_self"])
        self.assertNotContains(response, self.url("admin_delete_user", ADMIN_ID))


class EditUserTests(UserManagementBase):
    def post(self, user_id, **fields):
        data = {"first_name": "New", "last_name": "Name", "email": "new@example.com"}
        data.update(fields)
        return self.client.post(self.url("admin_edit_user", user_id), data)

    def test_edit_page_shows_a_read_only_id(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url("admin_edit_user", STUDENT_ID))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'value="%s" readonly' % STUDENT_ID)

    def test_edit_student_name_email_and_phone(self):
        self.sign_in(ADMIN_ID)
        response = self.post(STUDENT_ID, role="student", phone_number="0821234567")
        self.assertRedirects(response, self.url("admin_user_list"), fetch_redirect_response=False)
        user = User.objects.get(username=STUDENT_ID)
        self.assertEqual((user.first_name, user.last_name, user.email), ("New", "Name", "new@example.com"))
        self.assertIn("821234567", str(Student.objects.get(user=user).phone_number))

    def test_edit_lecturer_department(self):
        self.sign_in(ADMIN_ID)
        self.post(LECTURER_ID, role="lecturer", department="FENG")
        self.assertEqual(Lecture.objects.get(employee_id=LECTURER_ID).department, "FENG")

    def test_edit_admin_office_number(self):
        self.sign_in(ADMIN_ID)
        self.post(ADMIN_ID, role="admin", office_number="Faculty Admin")
        self.assertEqual(Admin.objects.get(employee_id=ADMIN_ID).office_number, "Faculty Admin")

    def test_unknown_office_number_is_rejected(self):
        self.sign_in(ADMIN_ID)
        response = self.post(ADMIN_ID, role="admin", office_number="B204")
        self.assertEqual(response.status_code, 200)
        self.assertIn("office_number", response.context["form"].errors)
        self.assertNotEqual(Admin.objects.get(employee_id=ADMIN_ID).office_number, "B204")

    def test_blank_email_gets_the_default_address(self):
        self.sign_in(ADMIN_ID)
        self.post(STUDENT_ID, role="student", email="")
        self.assertEqual(User.objects.get(username=STUDENT_ID).email, f"{STUDENT_ID}@edutrack.ac.za")

    def test_bad_email_is_rejected(self):
        self.sign_in(ADMIN_ID)
        response = self.post(STUDENT_ID, role="student", email="not-an-email")
        self.assertEqual(response.status_code, 200)
        self.assertIn("email", response.context["form"].errors)
        self.assertNotEqual(User.objects.get(username=STUDENT_ID).first_name, "New")

    def test_student_cannot_become_staff(self):
        # A student ID starts with 4 or 5, so it can never hold a staff role
        self.sign_in(ADMIN_ID)
        for role in ("admin", "lecturer"):
            response = self.post(STUDENT_ID, role=role)
            self.assertEqual(response.status_code, 200, role)
            self.assertIn("role", response.context["form"].errors, role)
        self.assertEqual(User.objects.get(username=STUDENT_ID).role, User.ROLE_STUDENT)
        self.assertEqual(
            [value for value, _ in response.context["form"].fields["role"].choices], [User.ROLE_STUDENT]
        )

    def test_staff_cannot_become_student(self):
        self.sign_in(ADMIN_ID)
        response = self.post(LECTURER_ID, role="student")
        self.assertEqual(response.status_code, 200)
        self.assertIn("role", response.context["form"].errors)
        self.assertEqual(User.objects.get(username=LECTURER_ID).role, User.ROLE_LECTURER)

    def test_lecturer_can_become_admin_and_back(self):
        self.sign_in(ADMIN_ID)
        self.post(LECTURER_ID, role="admin", office_number="Registry")
        user = User.objects.get(username=LECTURER_ID)
        self.assertEqual(user.role, User.ROLE_ADMIN)
        self.assertTrue(user.is_staff)
        self.assertTrue(Admin.objects.filter(employee_id=LECTURER_ID, office_number="Registry").exists())
        self.assertFalse(Lecture.objects.filter(employee_id=LECTURER_ID).exists())

        self.post(LECTURER_ID, role="lecturer", department="FLAW")
        user.refresh_from_db()
        self.assertEqual(user.role, User.ROLE_LECTURER)
        self.assertFalse(user.is_staff)
        self.assertEqual(Lecture.objects.get(employee_id=LECTURER_ID).department, "FLAW")
        self.assertFalse(Admin.objects.filter(employee_id=LECTURER_ID).exists())

    def test_lecturer_with_courses_cannot_change_role(self):
        Course.objects.create(course_code="CMPG111", course_name="Web", lecture=self.lecturer)
        self.sign_in(ADMIN_ID)
        response = self.post(LECTURER_ID, role="admin")
        self.assertEqual(response.status_code, 200)
        self.assertIn("role", response.context["form"].errors)
        self.assertEqual(User.objects.get(username=LECTURER_ID).role, User.ROLE_LECTURER)

    def test_admin_cannot_change_their_own_role(self):
        make_admin(SECOND_ADMIN_ID)
        self.sign_in(ADMIN_ID)
        response = self.post(ADMIN_ID, role="lecturer")
        self.assertEqual(response.status_code, 200)
        self.assertIn("role", response.context["form"].errors)
        self.assertEqual(User.objects.get(username=ADMIN_ID).role, User.ROLE_ADMIN)

    def test_last_active_admin_cannot_be_demoted(self):
        second = make_admin(SECOND_ADMIN_ID)
        # The first admin is deactivated, so the second admin is the only active admin
        User.objects.filter(pk=self.admin.user_id).update(is_active=False)
        form = EditUserForm(
            {"first_name": "", "last_name": "", "email": "", "role": "lecturer"},
            target=second.user,
            acting_user=self.admin.user,  # a different acting user, so only the last-admin rule is tested
        )
        self.assertFalse(form.is_valid())
        self.assertIn("role", form.errors)

    def test_form_only_offers_roles_that_fit_the_id(self):
        form = EditUserForm(target=self.student.user, acting_user=self.admin.user)
        self.assertEqual([value for value, _ in form.fields["role"].choices], ["student"])
        form = EditUserForm(target=self.lecturer.user, acting_user=self.admin.user)
        self.assertEqual(sorted(value for value, _ in form.fields["role"].choices), ["admin", "lecturer"])


class DeactivateTests(UserManagementBase):
    def toggle(self, user_id, action):
        return self.client.post(self.url("admin_toggle_active", user_id), {"action": action})

    def test_deactivate_and_reactivate(self):
        self.sign_in(ADMIN_ID)
        response = self.toggle(STUDENT_ID, "deactivate")
        self.assertRedirects(response, self.url("admin_user_list"), fetch_redirect_response=False)
        self.assertFalse(User.objects.get(username=STUDENT_ID).is_active)
        self.toggle(STUDENT_ID, "activate")
        self.assertTrue(User.objects.get(username=STUDENT_ID).is_active)

    def test_deactivated_users_cannot_sign_in(self):
        self.sign_in(ADMIN_ID)
        self.toggle(STUDENT_ID, "deactivate")
        self.client.logout()
        self.assertFalse(self.client.login(username=STUDENT_ID, password=PASSWORD))
        response = self.client.post(reverse("login"), {"username": STUDENT_ID, "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_reactivated_user_can_sign_in_again(self):
        self.sign_in(ADMIN_ID)
        self.toggle(STUDENT_ID, "deactivate")
        self.toggle(STUDENT_ID, "activate")
        self.client.logout()
        self.assertTrue(self.client.login(username=STUDENT_ID, password=PASSWORD))

    def test_an_open_session_stops_working_after_deactivation(self):
        student_client = self.client_class()
        self.assertTrue(student_client.login(username=STUDENT_ID, password=PASSWORD))
        self.assertEqual(student_client.get(reverse("student_dashboard")).status_code, 200)
        User.objects.filter(username=STUDENT_ID).update(is_active=False)
        response = student_client.get(reverse("student_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_records_are_kept_when_deactivated(self):
        course = Course.objects.create(course_code="CMPG111", course_name="Web", lecture=self.lecturer)
        Enrollment.objects.create(student=self.student, course=course)
        self.sign_in(ADMIN_ID)
        self.toggle(STUDENT_ID, "deactivate")
        self.assertTrue(Enrollment.objects.filter(student=self.student).exists())

    def test_admin_cannot_deactivate_themselves(self):
        make_admin(SECOND_ADMIN_ID)
        self.sign_in(ADMIN_ID)
        response = self.toggle(ADMIN_ID, "deactivate")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.get(username=ADMIN_ID).is_active)
        messages = [str(m) for m in self.client.get(self.url("admin_user_list")).context["messages"]]
        self.assertTrue(any("own account" in text for text in messages))

    def test_the_only_admin_cannot_deactivate_themselves(self):
        # With a single admin the "own account" rule and the "last admin" rule both apply
        self.sign_in(ADMIN_ID)
        self.toggle(ADMIN_ID, "deactivate")
        self.assertTrue(User.objects.get(username=ADMIN_ID).is_active)

    def test_last_active_admin_helper(self):
        from Students.views.user_admin_views import _is_last_active_admin

        second = make_admin(SECOND_ADMIN_ID)
        self.assertFalse(_is_last_active_admin(self.admin.user))
        User.objects.filter(pk=second.user_id).update(is_active=False)
        self.assertTrue(_is_last_active_admin(User.objects.get(pk=self.admin.user_id)))
        # An inactive admin is never "the last active admin"
        self.assertFalse(_is_last_active_admin(User.objects.get(pk=second.user_id)))
        # Lecturers and students are not admins
        self.assertFalse(_is_last_active_admin(self.lecturer.user))

    def test_another_admin_can_deactivate_a_second_admin(self):
        second = make_admin(SECOND_ADMIN_ID)
        self.sign_in(ADMIN_ID)
        self.toggle(SECOND_ADMIN_ID, "deactivate")
        self.assertFalse(User.objects.get(pk=second.user_id).is_active)


class DeleteUserTests(UserManagementBase):
    def delete(self, user_id, confirm_text=None):
        data = {} if confirm_text is None else {"confirm_text": confirm_text}
        return self.client.post(self.url("admin_delete_user", user_id), data)

    def test_delete_needs_the_typed_user_id(self):
        self.sign_in(ADMIN_ID)
        for text in (None, "", "wrong", "4210493"):
            response = self.delete(STUDENT_ID, text)
            self.assertEqual(response.status_code, 302, text)
            self.assertTrue(User.objects.filter(username=STUDENT_ID).exists(), text)
        messages = [str(m) for m in self.client.get(self.url("admin_user_list")).context["messages"]]
        self.assertTrue(any("Nothing was deleted" in text for text in messages))

    def test_delete_with_confirmation_removes_the_account_and_its_records(self):
        course = Course.objects.create(course_code="CMPG111", course_name="Web", lecture=self.lecturer)
        Enrollment.objects.create(student=self.student, course=course)
        assessment = Assessment.objects.create(course=course, name="Test", weight=50)
        AssessmentMark.objects.create(student=self.student, assessment=assessment, percentage=60)
        self.sign_in(ADMIN_ID)
        response = self.delete(STUDENT_ID, STUDENT_ID)
        self.assertRedirects(response, self.url("admin_user_list"), fetch_redirect_response=False)
        self.assertFalse(User.objects.filter(username=STUDENT_ID).exists())
        self.assertFalse(Student.objects.filter(student_number=STUDENT_ID).exists())
        self.assertFalse(AssessmentMark.objects.exists())
        self.assertFalse(Enrollment.objects.exists())
        # The course itself survives
        self.assertTrue(Course.objects.filter(course_code="CMPG111").exists())

    def test_deleting_a_lecturer_keeps_their_courses(self):
        Course.objects.create(course_code="CMPG111", course_name="Web", lecture=self.lecturer)
        self.sign_in(ADMIN_ID)
        self.delete(LECTURER_ID, LECTURER_ID)
        self.assertIsNone(Course.objects.get(course_code="CMPG111").lecture)

    def test_admin_cannot_delete_themselves(self):
        make_admin(SECOND_ADMIN_ID)
        self.sign_in(ADMIN_ID)
        self.delete(ADMIN_ID, ADMIN_ID)
        self.assertTrue(User.objects.filter(username=ADMIN_ID).exists())

    def test_the_only_admin_cannot_be_deleted(self):
        self.sign_in(ADMIN_ID)
        response = self.delete(ADMIN_ID, ADMIN_ID)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(User.objects.filter(username=ADMIN_ID).exists())

    def test_inactive_admin_can_be_deleted_while_another_admin_is_active(self):
        second = make_admin(SECOND_ADMIN_ID)
        User.objects.filter(pk=second.user_id).update(is_active=False)
        self.sign_in(ADMIN_ID)
        self.delete(SECOND_ADMIN_ID, SECOND_ADMIN_ID)
        self.assertFalse(User.objects.filter(username=SECOND_ADMIN_ID).exists())

    def test_the_list_page_has_the_confirmation_modal(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url("admin_user_list"))
        self.assertContains(response, 'id="deleteUserModal"')
        self.assertContains(response, 'name="confirm_text"')


class ResetPasswordTests(UserManagementBase):
    def test_reset_sets_the_default_password(self):
        self.sign_in(ADMIN_ID)
        response = self.client.post(self.url("admin_reset_password", STUDENT_ID))
        self.assertRedirects(response, self.url("admin_user_list"), fetch_redirect_response=False)
        user = User.objects.get(username=STUDENT_ID)
        self.assertTrue(user.check_password(DEFAULT_PASSWORD))
        self.assertFalse(user.check_password(PASSWORD))

    def test_reset_user_is_forced_to_change_on_next_login(self):
        self.sign_in(ADMIN_ID)
        self.client.post(self.url("admin_reset_password", STUDENT_ID))
        student_client = self.client_class()
        self.assertTrue(student_client.login(username=STUDENT_ID, password=DEFAULT_PASSWORD))
        response = student_client.get(reverse("student_dashboard"))
        self.assertRedirects(response, reverse("force_password_change"), fetch_redirect_response=False)

    def test_old_password_session_is_ended(self):
        student_client = self.client_class()
        self.assertTrue(student_client.login(username=STUDENT_ID, password=PASSWORD))
        self.sign_in(ADMIN_ID)
        self.client.post(self.url("admin_reset_password", STUDENT_ID))
        response = student_client.get(reverse("student_dashboard"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(reverse("login")))

    def test_admin_cannot_reset_their_own_password_here(self):
        self.sign_in(ADMIN_ID)
        self.client.post(self.url("admin_reset_password", ADMIN_ID))
        self.assertTrue(User.objects.get(username=ADMIN_ID).check_password(PASSWORD))
