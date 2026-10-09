from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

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

DEMO_PASSWORD = "Password123!"

ADMIN_ID = "20010001"
LECTURER_ID = "30010002"
STUDENT_ID = "42104938"
# The demo student used to have a 9-digit ID. That shape is no longer valid, so it is removed on every run.
LEGACY_STUDENT_IDS = ("421049381",)

DEMO_ACCOUNTS = (
    {
        "username": ADMIN_ID,
        "email": "admin@edutrack.ac.za",
        "role": User.ROLE_ADMIN,
        "first_name": "Demo",
        "last_name": "Admin",
    },
    {
        "username": LECTURER_ID,
        "email": "lecturer@edutrack.ac.za",
        "role": User.ROLE_LECTURER,
        "first_name": "Demo",
        "last_name": "Lecturer",
    },
    {
        "username": STUDENT_ID,
        "email": "42104938@edutrack.ac.za",
        "role": User.ROLE_STUDENT,
        "first_name": "Demo",
        "last_name": "Student",
    },
)

# Each course has its assessments as (name, weight %, student's mark % or None if not marked yet)
# and an attendance pattern: P = present, L = late, A = absent, E = excused
DEMO_COURSES = (
    {
        "course_code": "DEMO111",
        "course_name": "Introduction to Web Development",
        "credits": 12,
        "assessments": (
            ("Test 1", "20", "68"),
            ("Assignment 1", "30", "82"),
            ("Final Exam", "50", None),  # not marked yet, so the other weights are re-scaled
        ),
        "attendance": "PPLPAPEPPP",
    },
    {
        "course_code": "DEMO121",
        "course_name": "Databases Fundamentals",
        "credits": 12,
        "assessments": (
            ("Quiz", "40", "45"),
            ("Project", "60", "52"),
        ),
        "attendance": "PAPALAP",  # below the 80% attendance sub-minimum
    },
)

DEMO_CONDUCT_ENTRIES = (
    (-10, "Handed in an assignment late."),
    (-15, "Disrupted a lecture."),
)


class Command(BaseCommand):
    help = (
        "Create the demo admin, lecturer and student accounts (password: Password123!) "
        "plus two demo courses. Use --reset to wipe the demo data first. "
        "The demo accounts use the default password, so each person is asked to change it on first sign-in."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete the demo accounts and demo courses (and everything linked to them) before seeding again.",
        )

    def handle(self, *args, **options):
        with transaction.atomic():
            self._remove_legacy_accounts()
            if options["reset"]:
                self._wipe_demo_data()
            admin_user, lecturer_user, student_user = [self._save_account(row) for row in DEMO_ACCOUNTS]

            Admin.objects.get_or_create(
                employee_id=ADMIN_ID, defaults={"user": admin_user, "office_number": "Faculty Admin"}
            )
            lecturer, _ = Lecture.objects.get_or_create(
                employee_id=LECTURER_ID, defaults={"user": lecturer_user, "department": "FNAS"}
            )
            student, _ = Student.objects.get_or_create(
                student_number=STUDENT_ID, defaults={"user": student_user}
            )

            for course_data in DEMO_COURSES:
                self._seed_course(course_data, lecturer, student)
            self._seed_conduct(student, lecturer)

        self.stdout.write(self.style.SUCCESS(f"Demo data is ready. Password for every demo account: {DEMO_PASSWORD}"))

    def _remove_legacy_accounts(self):
        # Old 9-digit demo accounts can no longer be saved, so delete them (and their records)
        legacy = User.objects.filter(username__in=LEGACY_STUDENT_IDS)
        if legacy.exists():
            legacy.delete()
            self.stdout.write("Removed legacy 9-digit demo account(s).")

    def _wipe_demo_data(self):
        # Delete the demo courses first, then the demo users.
        # Deleting a user also removes their profile, enrolments, marks, attendance and conduct entries.
        course_codes = [row["course_code"] for row in DEMO_COURSES]
        Course.objects.filter(course_code__in=course_codes).delete()
        User.objects.filter(username__in=[row["username"] for row in DEMO_ACCOUNTS]).delete()
        self.stdout.write("Removed existing demo data.")

    def _save_account(self, account):
        is_admin = account["role"] == User.ROLE_ADMIN
        user, created = User.objects.update_or_create(
            username=account["username"],
            defaults={
                "email": account["email"],
                "role": account["role"],
                "first_name": account["first_name"],
                "last_name": account["last_name"],
                # The demo admin can also open the built-in Django admin site
                "is_staff": is_admin,
                "is_superuser": is_admin,
                "is_active": True,
            },
        )
        user.set_password(DEMO_PASSWORD)
        user.save()
        self.stdout.write(f"{'created' if created else 'updated'}: {user.username} ({user.email})")
        return user

    def _seed_course(self, data, lecturer, student):
        course, _ = Course.objects.update_or_create(
            course_code=data["course_code"],
            defaults={
                "course_name": data["course_name"],
                "credits": data["credits"],
                "lecture": lecturer,
            },
        )
        Enrollment.objects.get_or_create(student=student, course=course)

        for name, weight, mark in data["assessments"]:
            assessment, _ = Assessment.objects.update_or_create(
                course=course, name=name, defaults={"weight": Decimal(weight)}
            )
            if mark is not None:
                AssessmentMark.objects.update_or_create(
                    student=student,
                    assessment=assessment,
                    defaults={"percentage": Decimal(mark), "recorded_by": lecturer},
                )

        # One class a week, counting back from today
        today = timezone.localdate()
        for weeks_ago, status in enumerate(data["attendance"]):
            Attendance.objects.update_or_create(
                student=student,
                course=course,
                class_date=today - timedelta(weeks=weeks_ago),
                defaults={"status": status},
            )

    def _seed_conduct(self, student, lecturer):
        for points, description in DEMO_CONDUCT_ENTRIES:
            DisciplinaryHistory.objects.get_or_create(
                student=student,
                description=description,
                defaults={"points": points, "action_taken": "Verbal warning", "logged_by": lecturer},
            )
