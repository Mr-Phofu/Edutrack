from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone
from phonenumber_field.modelfields import PhoneNumberField

from .utils import (
    ADMIN_ID_RULE_TEXT,
    CONDUCT_MAX_POINTS_PER_ENTRY,
    LECTURE_ID_RULE_TEXT,
    STUDENT_ID_RULE_TEXT,
    generate_staff_id,
    generate_student_number,
    id_rule_text_for_role,
    is_valid_admin_id,
    is_valid_lecture_id,
    is_valid_student_number,
    is_valid_user_id_for_role,
)

PERCENTAGE_VALIDATORS = [MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))]


class User(AbstractUser):
    # username is the User ID: S + 7 digits, A + 7 digits, or L + 7 digits.

    ROLE_ADMIN = "admin"
    ROLE_LECTURER = "lecturer"
    ROLE_STUDENT = "student"
    ROLE_CHOICES = [
        (ROLE_ADMIN, "Admin"),
        (ROLE_LECTURER, "Lecturer"),
        (ROLE_STUDENT, "Student"),
    ]

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, blank=True, db_index=True)
    is_archived = models.BooleanField(default=False, db_index=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    # Wrong passwords in a row. Reset on a successful sign-in. Three locks the account.
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        indexes = [
            models.Index(fields=["first_name"], name="students_user_first_name_idx"),
            models.Index(fields=["last_name"], name="students_user_last_name_idx"),
            models.Index(fields=["role", "username"], name="students_user_role_user_idx"),
            models.Index(fields=["is_archived", "role"], name="students_user_arch_role_idx"),
        ]

    @property
    def user_id(self):
        return self.username

    def check_id_matches_role(self):
        # Skip accounts with no role (a plain Django superuser).
        user_id = (self.username or "").strip()
        if not self.role:
            return
        if not is_valid_user_id_for_role(user_id, self.role):
            raise ValidationError({"username": id_rule_text_for_role(self.role)})

    def clean(self):
        super().clean()
        self.check_id_matches_role()

    def save(self, *args, **kwargs):
        # Save never runs clean() on its own, so we check here as well
        self.check_id_matches_role()
        super().save(*args, **kwargs)


class _ProfileMixin:
    # Shared steps for the Admin, Lecture and Student profiles


    def _link_user(self, user_id, role):
        # Keep the login account in step with the profile ID and role
        self.user.username = user_id
        self.user.role = role
        if not self.user.email:
            self.user.email = f"{user_id}@edutrack.ac.za"
        if self.user.pk:
            self.user.save(update_fields=["username", "email", "role"])
        else:
            self.user.save()


class Admin(_ProfileMixin, models.Model):
    # Campus offices the admin dropdown can pick. Blank is allowed.
    OFFICE_CHOICES = [
        ("Faculty Admin", "Faculty Admin"),
        ("Registry", "Registry"),
        ("Examinations", "Examinations"),
        ("Student Affairs", "Student Affairs"),
        ("IT Services", "IT Services"),
        ("Finance", "Finance"),
        ("Library", "Library"),
        ("HOD Office", "HOD Office"),
        ("Admissions", "Admissions"),
        ("Academic Support", "Academic Support"),
        ("Residences", "Residences"),
        ("Campus Control", "Campus Control"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="admin_profile")
    employee_id = models.CharField(
        max_length=20,
        primary_key=True,
        verbose_name="Admin Employee ID",
    )
    office_number = models.CharField(max_length=40, blank=True, choices=OFFICE_CHOICES)

    @classmethod
    def office_field_choices(cls, extra=""):
        choices = [("", "Not assigned")] + list(cls.OFFICE_CHOICES)
        known = {value for value, _label in choices}
        extra = (extra or "").strip()
        if extra and extra not in known:
            choices.append((extra, extra))
        return choices

    def save(self, *args, **kwargs):
        if not self.employee_id:
            self.employee_id = generate_staff_id(Admin)
        if not is_valid_admin_id(self.employee_id):
            raise ValidationError(ADMIN_ID_RULE_TEXT)
        self._link_user(self.employee_id, User.ROLE_ADMIN)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Admin: {self.user.get_full_name() or self.user.username} ({self.employee_id})"


class Lecture(_ProfileMixin, models.Model):
    DEPARTMENTS = [
        ("FNAS", "Natural and Agricultural Sciences"),
        ("FENG", "Engineering"),
        ("FEMS", "Economics and Management Sciences"),
        ("FLAW", "Law"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="lecture")
    employee_id = models.CharField(
        max_length=20,
        primary_key=True,
        verbose_name="Lecture Employee ID",
    )
    department = models.CharField(max_length=100, choices=DEPARTMENTS, default="FNAS", db_index=True)

    def save(self, *args, **kwargs):
        if not self.employee_id:
            self.employee_id = generate_staff_id(Lecture)
        if not is_valid_lecture_id(self.employee_id):
            raise ValidationError(LECTURE_ID_RULE_TEXT)
        self._link_user(self.employee_id, User.ROLE_LECTURER)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Lecture: {self.user.get_full_name() or self.user.username} ({self.employee_id})"


class Student(_ProfileMixin, models.Model):
    STATUS_ACTIVE = "active"
    STATUS_SUSPENDED = "suspended"
    STATUS_GRADUATED = "graduated"
    STATUS_WITHDRAWN = "withdrawn"
    STATUS_CHOICES = [
        (STATUS_ACTIVE, "Active"),
        (STATUS_SUSPENDED, "Suspended"),
        (STATUS_GRADUATED, "Graduated"),
        (STATUS_WITHDRAWN, "Withdrawn"),
    ]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="student_profile")
    phone_number = PhoneNumberField(blank=True, region="ZA")
    student_number = models.CharField(
        max_length=20,
        primary_key=True,
        verbose_name="Student Number",
    )
    date_of_birth = models.DateField(null=True, blank=True)
    enrollment_status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_ACTIVE,
        db_index=True,
    )

    def save(self, *args, **kwargs):
        if not self.student_number:
            self.student_number = generate_student_number()
        if not is_valid_student_number(self.student_number):
            raise ValidationError(STUDENT_ID_RULE_TEXT)
        self._link_user(self.student_number, User.ROLE_STUDENT)
        super().save(*args, **kwargs)

    def __str__(self):
        display_name = self.user.get_full_name() or self.user.username
        return f"{display_name} ({self.student_number})"


class Course(models.Model):
    course_code = models.CharField(max_length=50, primary_key=True, verbose_name="course code")
    lecture = models.ForeignKey(
        Lecture,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="courses",
    )
    course_name = models.CharField(max_length=100, blank=True, db_index=True)
    credits = models.PositiveIntegerField(default=0)
    max_capacity = models.PositiveIntegerField(default=500)
    is_archived = models.BooleanField(default=False, db_index=True)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    class Meta:
        indexes = [
            models.Index(fields=["is_archived", "course_code"], name="students_course_arch_idx"),
        ]

    def __str__(self):
        return f"{self.course_code} - {self.course_name}"


class Enrollment(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="enrollment")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="courses_registerd")
    enrollment_date = models.DateField(auto_now_add=True)

    class Meta:
        unique_together = ("student", "course")
        indexes = [
            models.Index(fields=["course", "student"], name="students_enrol_course_stu_idx"),
        ]

    def __str__(self):
        return f"{self.student.student_number} in {self.course.course_code}"


class Assessment(models.Model):
    """
    One piece of assessed work in a course (test, assignment, exam).
    The weight is the share of the final course mark, in percent.
    """

    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="assessments")
    name = models.CharField(max_length=100)
    weight = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(Decimal("100"))],
        help_text="Share of the final course mark, in percent.",
    )
    published = models.BooleanField(default=True, db_index=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["course", "name"], name="unique_assessment_name_per_course"),
        ]
        ordering = ["course_id", "id"]

    def clean(self):
        super().clean()
        # All the weights in one course may not add up to more than 100%
        if self.course_id and self.weight is not None:
            others = Assessment.objects.filter(course_id=self.course_id).exclude(pk=self.pk)
            used = sum((row.weight for row in others), Decimal("0"))
            if used + self.weight > Decimal("100"):
                raise ValidationError(
                    {"weight": f"Weights for this course would add up to {used + self.weight}%. The limit is 100%."}
                )

    def __str__(self):
        return f"{self.course_id} - {self.name} ({self.weight}%)"


class AssessmentMark(models.Model):
    """One student's score for one assessment. The score is out of 100."""

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="assessment_marks")
    assessment = models.ForeignKey(Assessment, on_delete=models.CASCADE, related_name="marks")
    score = models.DecimalField(max_digits=5, decimal_places=2, validators=PERCENTAGE_VALIDATORS)
    recorded_by = models.ForeignKey(
        Lecture,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recorded_marks",
    )
    date_recorded = models.DateField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["student", "assessment"], name="unique_mark_per_assessment"),
        ]
        indexes = [
            models.Index(fields=["student"], name="students_mark_student_idx"),
            models.Index(fields=["score"], name="students_mark_score_idx"),
        ]

    def __str__(self):
        return f"{self.student.student_number} {self.assessment}: {self.score}%"


class Attendance(models.Model):
    STATUS_PRESENT = "P"
    STATUS_LATE = "L"
    STATUS_ABSENT = "A"
    STATUS_EXCUSED = "E"
    STATUS = [
        (STATUS_PRESENT, "Present"),
        (STATUS_LATE, "Late"),
        (STATUS_ABSENT, "Absent"),
        (STATUS_EXCUSED, "Excused"),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="attendance")
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="courses_attended")
    class_date = models.DateField()
    status = models.CharField(max_length=1, choices=STATUS)

    class Meta:
        unique_together = ("student", "course", "class_date")
        indexes = [
            models.Index(fields=["student", "course"], name="students_att_stu_course_idx"),
            models.Index(fields=["class_date"], name="students_att_class_date_idx"),
            models.Index(fields=["status"], name="students_att_status_idx"),
        ]

    def __str__(self):
        return f"{self.student.student_number} {self.course.course_code} {self.class_date} {self.status}"


class DisciplinaryHistory(models.Model):
    """
    One conduct entry. Points are positive for good behaviour (merit) and
    negative for bad behaviour (demerit). The conduct score is worked out from these.
    """

    student = models.ForeignKey(
        Student,
        on_delete=models.CASCADE,
        related_name="disciplinary_records",
    )
    incident_date = models.DateField(auto_now_add=True)
    description = models.TextField()
    action_taken = models.CharField(max_length=100, blank=True)
    points = models.IntegerField(
        default=0,
        validators=[
            MinValueValidator(-CONDUCT_MAX_POINTS_PER_ENTRY),
            MaxValueValidator(CONDUCT_MAX_POINTS_PER_ENTRY),
        ],
    )
    logged_by = models.ForeignKey(
        Lecture,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="conduct_entries",
    )

    class Meta:
        verbose_name_plural = "Disciplinary Histories"

    def __str__(self):
        return f"{self.points:+d} points for {self.student.student_number} on {self.incident_date}"


class AuditLog(models.Model):
    """
    Append-only record of who did what. Rows are created by log_action(); the
    admin viewer never edits or deletes them.
    """

    ACTION_LOGIN = "login"
    ACTION_LOGOUT = "logout"
    ACTION_USER_CREATE = "user_create"
    ACTION_USER_EDIT = "user_edit"
    ACTION_USER_DEACTIVATE = "user_deactivate"
    ACTION_USER_ACTIVATE = "user_activate"
    ACTION_USER_DELETE = "user_delete"
    ACTION_PASSWORD_RESET = "password_reset"
    ACTION_PASSWORD_CHANGE = "password_change"
    ACTION_MARK_CREATE = "mark_create"
    ACTION_MARK_UPDATE = "mark_update"
    ACTION_COURSE_CREATE = "course_create"
    ACTION_COURSE_EDIT = "course_edit"
    ACTION_COURSE_DELETE = "course_delete"
    ACTION_ASSESSMENT_DELETE = "assessment_delete"
    ACTION_COURSE_ASSIGN = "course_assign"
    ACTION_ENROLMENT_ADD = "enrolment_add"
    ACTION_ENROLMENT_REMOVE = "enrolment_remove"
    ACTION_ATTENDANCE_SAVE = "attendance_save"
    ACTION_CONDUCT_LOG = "conduct_log"
    ACTION_CHOICES = [
        (ACTION_LOGIN, "Sign-in"),
        (ACTION_LOGOUT, "Sign-out"),
        (ACTION_USER_CREATE, "User created"),
        (ACTION_USER_EDIT, "User edited"),
        (ACTION_USER_DEACTIVATE, "User deactivated"),
        (ACTION_USER_ACTIVATE, "User activated"),
        (ACTION_USER_DELETE, "User deleted"),
        (ACTION_PASSWORD_RESET, "Password reset"),
        (ACTION_PASSWORD_CHANGE, "Password changed"),
        (ACTION_MARK_CREATE, "Mark created"),
        (ACTION_MARK_UPDATE, "Mark updated"),
        (ACTION_COURSE_CREATE, "Course created"),
        (ACTION_COURSE_EDIT, "Course edited"),
        (ACTION_COURSE_DELETE, "Course deleted"),
        (ACTION_ASSESSMENT_DELETE, "Assessment deleted"),
        (ACTION_COURSE_ASSIGN, "Course assigned"),
        (ACTION_ENROLMENT_ADD, "Enrolment added"),
        (ACTION_ENROLMENT_REMOVE, "Enrolment removed"),
        (ACTION_ATTENDANCE_SAVE, "Attendance saved"),
        (ACTION_CONDUCT_LOG, "Conduct logged"),
    ]

    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_events",
    )
    action = models.CharField(max_length=40, choices=ACTION_CHOICES, db_index=True)
    target_type = models.CharField(max_length=50, blank=True, db_index=True)
    target_id = models.CharField(max_length=80, blank=True)
    details = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-timestamp", "-id"]
        indexes = [
            models.Index(fields=["action", "timestamp"], name="students_audit_action_ts_idx"),
            models.Index(fields=["actor", "timestamp"], name="students_audit_actor_ts_idx"),
        ]

    def __str__(self):
        who = self.actor.username if self.actor_id else "system"
        return f"{self.timestamp} {who} {self.action} {self.target_type}:{self.target_id}"
