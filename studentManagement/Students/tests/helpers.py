"""Shared helpers for the EduTrack tests."""

from Students.models import Admin, Lecture, Student, User

# Test accounts use a password that is NOT the default one, so the force-password-change
# middleware lets them straight through to the dashboards.
PASSWORD = "EduTrack#Test2026"

# The default password handed to new accounts (the middleware redirects people who still have it)
DEFAULT_PASSWORD = "Password123!"

# Example IDs that follow the rules
ADMIN_ID = "20010001"
LECTURER_ID = "30010002"
OTHER_LECTURER_ID = "30010003"
STUDENT_ID = "42104938"
OTHER_STUDENT_ID = "42104939"


def make_student(number, first_name="Test", last_name="", password=PASSWORD):
    user = User.objects.create_user(
        username=number,
        password=password,
        role=User.ROLE_STUDENT,
        first_name=first_name,
        last_name=last_name,
    )
    return Student.objects.create(user=user, student_number=number)


def make_lecturer(employee_id, password=PASSWORD):
    user = User.objects.create_user(username=employee_id, password=password, role=User.ROLE_LECTURER)
    return Lecture.objects.create(user=user, employee_id=employee_id)


def make_admin(employee_id, password=PASSWORD):
    user = User.objects.create_user(username=employee_id, password=password, role=User.ROLE_ADMIN)
    return Admin.objects.create(user=user, employee_id=employee_id)


class LoggedInMixin:
    """Small shortcut for signing in as one of the test accounts."""

    def sign_in(self, user_id, password=PASSWORD):
        self.client.logout()
        self.assertTrue(self.client.login(username=user_id, password=password), user_id)
