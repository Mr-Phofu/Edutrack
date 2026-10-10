"""Tests for the admin portal: ID rules and the create-user view."""

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from Students.forms import CreateUserForm
from Students.models import Admin, Lecture, Student, User
from Students.utils import (
    DEFAULT_PASSWORD,
    generate_staff_id,
    generate_student_number,
    is_valid_staff_id,
    is_valid_student_number,
    is_valid_user_id_for_role,
)

from .helpers import ADMIN_ID, LECTURER_ID, STUDENT_ID, LoggedInMixin, make_admin, make_lecturer, make_student

VALID_STAFF_IDS = ["A0010001", "L0010002", "A0000000", "A9999999", "L0000000", "L9999999"]
INVALID_STAFF_IDS = [
    "10010001",  # first digit 1
    "S0010001",  # first digit 4 belongs to students
    "S0010001",
    "00010001",
    "2001000",  # 7 digits
    "200100011",  # 9 digits
    "",
    " ",
    "2001000a",  # letter
    "2001-001",
    "20 10001",
    "２００１０００１",  # full-width digits are not digits for our purposes
]
VALID_STUDENT_IDS = ["S2104938", "S0000000", "S9999999", "S0000000", "S9999999"]
INVALID_STUDENT_IDS = [
    "L2104938",  # first digit 3 belongs to staff
    "A2104938",
    "62104938",
    "02104938",
    "4210493",  # 7 digits
    "421049381",  # 9 digits (the old format)
    "",
    "4210493a",
    "abcdefgh",
    "4210 938",
    "４２１０４９３８",  # full-width digits
]


class IdValidationRuleTests(SimpleTestCase):
    def test_valid_staff_ids(self):
        for value in VALID_STAFF_IDS:
            with self.subTest(value=value):
                self.assertTrue(is_valid_staff_id(value))
                self.assertFalse(is_valid_user_id_for_role(value, "student"))
                if value.startswith("A"):
                    self.assertTrue(is_valid_user_id_for_role(value, "admin"))
                    self.assertFalse(is_valid_user_id_for_role(value, "lecturer"))
                else:
                    self.assertTrue(is_valid_user_id_for_role(value, "lecturer"))
                    self.assertFalse(is_valid_user_id_for_role(value, "admin"))

    def test_invalid_staff_ids(self):
        for value in INVALID_STAFF_IDS:
            with self.subTest(value=value):
                self.assertFalse(is_valid_staff_id(value))
                self.assertFalse(is_valid_user_id_for_role(value, "admin"))
                self.assertFalse(is_valid_user_id_for_role(value, "lecturer"))

    def test_valid_student_ids(self):
        for value in VALID_STUDENT_IDS:
            with self.subTest(value=value):
                self.assertTrue(is_valid_student_number(value))
                self.assertTrue(is_valid_user_id_for_role(value, "student"))
                self.assertFalse(is_valid_user_id_for_role(value, "admin"))
                self.assertFalse(is_valid_user_id_for_role(value, "lecturer"))

    def test_invalid_student_ids(self):
        for value in INVALID_STUDENT_IDS:
            with self.subTest(value=value):
                self.assertFalse(is_valid_student_number(value))
                self.assertFalse(is_valid_user_id_for_role(value, "student"))

    def test_none_and_unknown_roles_are_rejected(self):
        self.assertFalse(is_valid_student_number(None))
        self.assertFalse(is_valid_staff_id(None))
        self.assertFalse(is_valid_user_id_for_role("S2104938", "teacher"))
        self.assertFalse(is_valid_user_id_for_role("S2104938", ""))

    def test_surrounding_spaces_are_ignored(self):
        self.assertTrue(is_valid_student_number(" S2104938 "))
        self.assertTrue(is_valid_staff_id(" A0010001 "))

    def test_default_password_value(self):
        self.assertEqual(DEFAULT_PASSWORD, "Password123!")


class GeneratedIdTests(TestCase):
    def test_generated_ids_are_eight_digits_with_the_right_prefix(self):
        for _ in range(25):
            self.assertRegex(generate_student_number(), r"^S[0-9]{7}$")
            self.assertRegex(generate_staff_id(Admin), r"^A[0-9]{7}$")
            self.assertRegex(generate_staff_id(Lecture), r"^L[0-9]{7}$")


class ModelIdValidationTests(TestCase):
    def test_nine_digit_student_number_is_rejected_on_save(self):
        user = User(username="421049381", role=User.ROLE_STUDENT)
        with self.assertRaises(ValidationError):
            user.save()
        user = User.objects.create_user(username="S2104938", role=User.ROLE_STUDENT)
        with self.assertRaises(ValidationError):
            Student.objects.create(user=user, student_number="421049381")

    def test_staff_id_cannot_be_used_as_student_number(self):
        user = User.objects.create_user(username="A0010001", role=User.ROLE_ADMIN)
        with self.assertRaises(ValidationError):
            Student.objects.create(user=user, student_number="A0010001")


class CreateUserFormTests(TestCase):
    def build(self, **overrides):
        data = {"role": "student", "user_id": "S2104938", "first_name": "Sam", "last_name": "S", "password": ""}
        data.update(overrides)
        return CreateUserForm(data)

    def test_valid_ids_pass_for_each_role(self):
        for role, user_id in (("student", "S2104938"), ("student", "S1234567"), ("lecturer", "L0010002"), ("admin", "A0010001")):
            with self.subTest(role=role, user_id=user_id):
                self.assertTrue(self.build(role=role, user_id=user_id).is_valid())

    def test_wrong_prefix_for_role_is_rejected(self):
        for role, user_id in (("student", "L0010002"), ("student", "A0010001"), ("admin", "S2104938"), ("lecturer", "S1234567")):
            with self.subTest(role=role, user_id=user_id):
                form = self.build(role=role, user_id=user_id)
                self.assertFalse(form.is_valid())
                self.assertIn("user_id", form.errors)

    def test_bad_length_and_non_digits_are_rejected(self):
        for role, user_id in (
            ("student", "4210493"),
            ("student", "421049381"),
            ("student", "4210493x"),
            ("lecturer", "3001000"),
            ("lecturer", "300100022"),
            ("admin", "2001000a"),
        ):
            with self.subTest(role=role, user_id=user_id):
                form = self.build(role=role, user_id=user_id)
                self.assertFalse(form.is_valid())
                self.assertIn("user_id", form.errors)

    def test_blank_password_means_default_password(self):
        form = self.build()
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["password"], DEFAULT_PASSWORD)
        self.assertTrue(form.used_default_password)

    def test_typed_password_is_kept_and_checked(self):
        form = self.build(password="Str0ng-Pass-99")
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["password"], "Str0ng-Pass-99")
        self.assertFalse(form.used_default_password)
        weak = self.build(password="12345678")
        self.assertFalse(weak.is_valid())
        self.assertIn("password", weak.errors)

    def test_duplicate_id_is_rejected(self):
        make_student("S2104938")
        form = self.build()
        self.assertFalse(form.is_valid())
        self.assertIn("user_id", form.errors)

    def test_blank_student_id_generates_valid_unique_id(self):
        form = self.build(user_id="")
        self.assertTrue(form.is_valid())
        user_id = form.cleaned_data["user_id"]
        self.assertRegex(user_id, r"^S[0-9]{7}$")
        self.assertTrue(is_valid_student_number(user_id))

    def test_blank_staff_id_generates_valid_id(self):
        form = self.build(role="admin", user_id="")
        self.assertTrue(form.is_valid())
        self.assertRegex(form.cleaned_data["user_id"], r"^A[0-9]{7}$")

    def test_office_must_be_a_known_campus_office(self):
        bad = self.build(role="admin", user_id="A0010088", office_number="B204")
        self.assertFalse(bad.is_valid())
        self.assertIn("office_number", bad.errors)
        good = self.build(role="admin", user_id="A0010088", office_number="Library")
        self.assertTrue(good.is_valid())
        self.assertEqual(good.cleaned_data["office_number"], "Library")


class CreateUserViewTests(LoggedInMixin, TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_admin(ADMIN_ID)
        make_lecturer(LECTURER_ID)
        make_student(STUDENT_ID)
        cls.url = reverse("admin_create_user")

    def post(self, **fields):
        data = {"first_name": "New", "last_name": "Person", "password": ""}
        data.update(fields)
        return self.client.post(self.url, data)

    # -- access --

    def test_anonymous_is_sent_to_login(self):
        for method in (self.client.get, self.client.post):
            response = method(self.url)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response.url.startswith(reverse("login")))

    def test_other_roles_are_forbidden(self):
        for user_id in (LECTURER_ID, STUDENT_ID):
            self.sign_in(user_id)
            self.assertEqual(self.client.get(self.url).status_code, 403, user_id)
            response = self.post(role="student", user_id="S2104999")
            self.assertEqual(response.status_code, 403, user_id)
        self.assertFalse(User.objects.filter(username="S2104999").exists())

    # -- page --

    def test_form_page_has_csrf_token_and_rules(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, "start with S")
        self.assertContains(response, 'id="generate-user-id"')

    # -- creating --

    def test_creates_a_student_with_the_default_password(self):
        self.sign_in(ADMIN_ID)
        response = self.post(role="student", user_id="S2104999")
        self.assertRedirects(response, reverse("admin_dashboard"), fetch_redirect_response=False)
        user = User.objects.get(username="S2104999")
        self.assertEqual(user.role, User.ROLE_STUDENT)
        self.assertTrue(user.check_password(DEFAULT_PASSWORD))
        self.assertTrue(Student.objects.filter(student_number="S2104999", user=user).exists())

    def test_creates_a_lecturer_and_an_admin(self):
        self.sign_in(ADMIN_ID)
        self.post(role="lecturer", user_id="L0010099", department="FENG")
        self.post(role="admin", user_id="A0010099")
        self.assertEqual(Lecture.objects.get(employee_id="L0010099").department, "FENG")
        new_admin = User.objects.get(username="A0010099")
        self.assertTrue(new_admin.is_staff)
        self.assertTrue(Admin.objects.filter(employee_id="A0010099").exists())
        self.assertTrue(new_admin.check_password(DEFAULT_PASSWORD))

    def test_a_typed_password_is_used_instead_of_the_default(self):
        self.sign_in(ADMIN_ID)
        self.post(role="student", user_id="S2104998", password="Str0ng-Pass-99")
        user = User.objects.get(username="S2104998")
        self.assertTrue(user.check_password("Str0ng-Pass-99"))
        self.assertFalse(user.check_password(DEFAULT_PASSWORD))

    def test_success_message_mentions_the_default_password(self):
        self.sign_in(ADMIN_ID)
        response = self.client.post(
            self.url, {"role": "student", "user_id": "S2104997", "password": ""}, follow=True
        )
        messages = [str(message) for message in response.context["messages"]]
        self.assertTrue(any("default password" in text for text in messages))

    def test_invalid_ids_create_nothing_and_show_errors(self):
        self.sign_in(ADMIN_ID)
        attempts = [
            ("student", "L0010009"),  # staff prefix for a student
            ("student", "421049381"),  # 9 digits
            ("student", "4210493"),  # 7 digits
            ("student", "4210493x"),  # not digits
            ("admin", "S2104938"),  # student prefix for an admin
            ("lecturer", "10010001"),  # unknown prefix
            ("lecturer", "2001000"),
        ]
        before = User.objects.count()
        for role, user_id in attempts:
            response = self.post(role=role, user_id=user_id)
            self.assertEqual(response.status_code, 200, (role, user_id))
            self.assertIn("user_id", response.context["form"].errors, (role, user_id))
            self.assertContains(response, "digits", msg_prefix=f"{role} {user_id}")
        self.assertEqual(User.objects.count(), before)

    def test_duplicate_id_is_rejected(self):
        self.sign_in(ADMIN_ID)
        response = self.post(role="student", user_id=STUDENT_ID)
        self.assertEqual(response.status_code, 200)
        self.assertIn("user_id", response.context["form"].errors)
        self.assertContains(response, "User ID is already in use.")
        self.assertEqual(User.objects.filter(username=STUDENT_ID).count(), 1)

    def test_generate_returns_a_free_id_for_the_role(self):
        self.sign_in(ADMIN_ID)
        response = self.client.get(reverse("admin_generate_user_id"), {"role": "lecturer"})
        self.assertEqual(response.status_code, 200)
        user_id = response.json()["user_id"]
        self.assertRegex(user_id, r"^L[0-9]{7}$")
        self.assertFalse(User.objects.filter(username=user_id).exists())

    def test_blank_student_id_creates_a_valid_unique_account(self):
        self.sign_in(ADMIN_ID)
        before = set(Student.objects.values_list("student_number", flat=True))
        response = self.post(role="student", user_id="")
        self.assertRedirects(response, reverse("admin_dashboard"), fetch_redirect_response=False)
        created = Student.objects.exclude(student_number__in=before)
        self.assertEqual(created.count(), 1)
        number = created.get().student_number
        self.assertRegex(number, r"^S[0-9]{7}$")
        self.assertTrue(is_valid_student_number(number))
        self.assertTrue(User.objects.filter(username=number, role=User.ROLE_STUDENT).exists())
        self.assertNotIn(number, (STUDENT_ID, ADMIN_ID, LECTURER_ID))

    def test_blank_student_ids_are_unique_across_creates(self):
        self.sign_in(ADMIN_ID)
        self.post(role="student", user_id="")
        self.post(role="student", user_id="")
        numbers = list(
            Student.objects.exclude(student_number=STUDENT_ID).values_list("student_number", flat=True)
        )
        self.assertEqual(len(numbers), 2)
        self.assertEqual(len(set(numbers)), 2)
        for number in numbers:
            self.assertRegex(number, r"^S[0-9]{7}$")

    def test_create_admin_with_campus_office(self):
        self.sign_in(ADMIN_ID)
        self.post(role="admin", user_id="A0010088", office_number="Examinations")
        self.assertEqual(Admin.objects.get(employee_id="A0010088").office_number, "Examinations")

    def test_create_admin_rejects_unknown_office(self):
        self.sign_in(ADMIN_ID)
        response = self.post(role="admin", user_id="A0010088", office_number="Room A101")
        self.assertEqual(response.status_code, 200)
        self.assertIn("office_number", response.context["form"].errors)
        self.assertFalse(User.objects.filter(username="A0010088").exists())
