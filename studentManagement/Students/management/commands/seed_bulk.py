"""
Create a large, repeatable data set for search / performance checks (NFR01).

Password for every generated account: BulkSeed#2026
(not the default Password123!, so the forced-password middleware lets them through).

IDs:
  students  S8000000-S8000499
  lecturers L8000000-L8000009
  courses   BLK101-BLK120

--clear removes only these generated rows (first_name BulkSeed, course codes BLK*).
"""

import random
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from Students.models import (
    Assessment,
    AssessmentMark,
    Attendance,
    Course,
    Enrollment,
    Lecture,
    Student,
    User,
)

BULK_PASSWORD = "BulkSeed#2026"
FIRST_NAME = "BulkSeed"
RNG_SEED = 2026
STUDENT_START = 48000000
STUDENT_COUNT = 500
LECTURER_START = 38000000
LECTURER_COUNT = 10
COURSE_COUNT = 20
COURSE_PREFIX = "BLK"
ENROLMENTS_PER_STUDENT = 3


def _student_ids():
    # S + 7 digits. 48000000 becomes S8000000.
    return [f"S{(STUDENT_START + index) % 10000000:07d}" for index in range(STUDENT_COUNT)]


def _lecturer_ids():
    return [f"L{(LECTURER_START + index) % 10000000:07d}" for index in range(LECTURER_COUNT)]


def _course_codes():
    return [f"{COURSE_PREFIX}{101 + index}" for index in range(COURSE_COUNT)]


class Command(BaseCommand):
    help = (
        f"Create {STUDENT_COUNT} students, {LECTURER_COUNT} lecturers, {COURSE_COUNT} courses "
        f"and related enrolments/marks/attendance. Password: {BULK_PASSWORD}. "
        "Idempotent. Use --clear to remove only generated records."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Delete only BulkSeed users and BLK* courses (and rows that cascade from them).",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            self._clear()
            self.stdout.write(self.style.SUCCESS("Removed generated bulk records."))
            return

        rng = random.Random(RNG_SEED)
        with transaction.atomic():
            lecturers = self._seed_lecturers()
            courses = self._seed_courses(lecturers)
            students = self._seed_students()
            self._seed_enrolments_marks_attendance(rng, students, lecturers, courses)

        self.stdout.write(
            self.style.SUCCESS(
                f"Bulk seed ready: {STUDENT_COUNT} students, {LECTURER_COUNT} lecturers, "
                f"{COURSE_COUNT} courses. Password: {BULK_PASSWORD}"
            )
        )

    def _clear(self):
        Course.objects.filter(course_code__startswith=COURSE_PREFIX).delete()
        User.objects.filter(first_name=FIRST_NAME).delete()

    def _seed_lecturers(self):
        hashed = make_password(BULK_PASSWORD)
        departments = [code for code, _label in Lecture.DEPARTMENTS]
        ids = _lecturer_ids()
        existing = set(User.objects.filter(username__in=ids).values_list("username", flat=True))
        User.objects.bulk_create(
            [
                User(
                    username=user_id,
                    email=f"{user_id}@edutrack.ac.za",
                    role=User.ROLE_LECTURER,
                    first_name=FIRST_NAME,
                    last_name=f"Lecturer{index}",
                    password=hashed,
                    is_active=True,
                )
                for index, user_id in enumerate(ids)
                if user_id not in existing
            ]
        )
        users = {user.username: user for user in User.objects.filter(username__in=ids)}
        existing_profiles = set(Lecture.objects.filter(employee_id__in=ids).values_list("employee_id", flat=True))
        Lecture.objects.bulk_create(
            [
                Lecture(user=users[user_id], employee_id=user_id, department=departments[index % len(departments)])
                for index, user_id in enumerate(ids)
                if user_id not in existing_profiles
            ]
        )
        return list(Lecture.objects.filter(employee_id__in=ids).select_related("user").order_by("employee_id"))

    def _seed_courses(self, lecturers):
        codes = _course_codes()
        existing = set(Course.objects.filter(course_code__in=codes).values_list("course_code", flat=True))
        Course.objects.bulk_create(
            [
                Course(
                    course_code=code,
                    course_name=f"Bulk Course {code}",
                    credits=12,
                    lecture=lecturers[index % len(lecturers)],
                    max_capacity=500,
                )
                for index, code in enumerate(codes)
                if code not in existing
            ]
        )
        return list(Course.objects.filter(course_code__in=codes).order_by("course_code"))

    def _seed_students(self):
        hashed = make_password(BULK_PASSWORD)
        ids = _student_ids()
        existing = set(User.objects.filter(username__in=ids).values_list("username", flat=True))
        User.objects.bulk_create(
            [
                User(
                    username=user_id,
                    email=f"{user_id}@edutrack.ac.za",
                    role=User.ROLE_STUDENT,
                    first_name=FIRST_NAME,
                    last_name=f"Student{index}",
                    password=hashed,
                    is_active=True,
                )
                for index, user_id in enumerate(ids)
                if user_id not in existing
            ]
        )
        users = {user.username: user for user in User.objects.filter(username__in=ids)}
        existing_profiles = set(Student.objects.filter(student_number__in=ids).values_list("student_number", flat=True))
        Student.objects.bulk_create(
            [
                Student(user=users[user_id], student_number=user_id, enrollment_status=Student.STATUS_ACTIVE)
                for user_id in ids
                if user_id not in existing_profiles
            ]
        )
        return list(Student.objects.filter(student_number__in=ids).select_related("user").order_by("student_number"))

    def _seed_enrolments_marks_attendance(self, rng, students, lecturers, courses):
        assessments_by_course = {}
        for course in courses:
            rows = []
            for name, weight in (("Test 1", "40"), ("Exam", "60")):
                assessment, _created = Assessment.objects.get_or_create(
                    course=course, name=name, defaults={"weight": Decimal(weight), "published": True}
                )
                rows.append(assessment)
            assessments_by_course[course.course_code] = rows

        existing_enrol = set(
            Enrollment.objects.filter(student__in=students, course__in=courses).values_list(
                "student_id", "course_id"
            )
        )
        enrol_rows = []
        chosen = {}
        for student in students:
            picked = rng.sample(courses, k=min(ENROLMENTS_PER_STUDENT, len(courses)))
            chosen[student.student_number] = picked
            for course in picked:
                key = (student.student_number, course.course_code)
                if key not in existing_enrol:
                    enrol_rows.append(Enrollment(student=student, course=course))
        Enrollment.objects.bulk_create(enrol_rows)

        existing_marks = set(
            AssessmentMark.objects.filter(student__in=students, assessment__course__in=courses).values_list(
                "student_id", "assessment_id"
            )
        )
        mark_rows = []
        for student in students:
            lecturer = lecturers[int(student.student_number[1:]) % len(lecturers)]
            for course in chosen[student.student_number]:
                for assessment in assessments_by_course[course.course_code]:
                    key = (student.student_number, assessment.id)
                    if key in existing_marks:
                        continue
                    percent = Decimal(rng.randint(35, 95))
                    mark_rows.append(
                        AssessmentMark(
                            student=student,
                            assessment=assessment,
                            score=percent,
                            recorded_by=lecturer,
                        )
                    )
        AssessmentMark.objects.bulk_create(mark_rows)

        today = timezone.localdate()
        statuses = (Attendance.STATUS_PRESENT, Attendance.STATUS_PRESENT, Attendance.STATUS_LATE, Attendance.STATUS_ABSENT)
        existing_att = set(
            Attendance.objects.filter(student__in=students, course__in=courses).values_list(
                "student_id", "course_id", "class_date"
            )
        )
        att_rows = []
        for student in students:
            for course in chosen[student.student_number]:
                for weeks_ago in range(3):
                    class_date = today - timedelta(weeks=weeks_ago)
                    key = (student.student_number, course.course_code, class_date)
                    if key in existing_att:
                        continue
                    att_rows.append(
                        Attendance(
                            student=student,
                            course=course,
                            class_date=class_date,
                            status=rng.choice(statuses),
                        )
                    )
        Attendance.objects.bulk_create(att_rows)
