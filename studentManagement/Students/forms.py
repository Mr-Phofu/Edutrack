from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import F
from django.utils import timezone
from phonenumber_field.formfields import PhoneNumberField as PhoneNumberFormField

from .models import Admin, Assessment, Attendance, AuditLog, Course, Enrollment, Lecture, Student, User
from .utils import (
    ASSESSMENT_MAX_MARK,
    ASSESSMENT_MIN_MARK,
    CONDUCT_MAX_POINTS_PER_ENTRY,
    DEFAULT_PASSWORD,
    generate_user_id_for_role,
    id_rule_text_for_role,
    is_valid_user_id_for_role,
)


class BootstrapFormMixin:
    # Gives every field the Bootstrap class so templates do not have to
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css_class = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css_class)


# Same sentence for an unknown User ID and a wrong password. UC02 lock uses the other sentence.
INCORRECT_CREDENTIALS_MESSAGE = "password or user id is incorrect"
DEACTIVATED_ACCOUNT_MESSAGE = "Your account has been deactivated. Contact your administrator."
MAX_FAILED_LOGINS = 3


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    error_messages = {
        "invalid_login": INCORRECT_CREDENTIALS_MESSAGE,
        "inactive": DEACTIVATED_ACCOUNT_MESSAGE,
    }
    username = forms.CharField(label="User ID", widget=forms.TextInput(attrs={"autocomplete": "username"}))
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def clean_username(self):
        return (self.cleaned_data.get("username") or "").strip()

    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if getattr(user, "is_archived", False):
            raise ValidationError("This account has been archived and cannot sign in.", code="archived")

    def get_invalid_login_error(self):
        # Same sentence for a bad user id and a bad password.
        return ValidationError("password or user id is incorrect", code="invalid_login")

    def clean(self):
        username = self.cleaned_data.get("username")
        password = self.cleaned_data.get("password")
        if not username or not password:
            return self.cleaned_data

        account = User.objects.filter(username=username).first()
        # Locked or switched off: do not say whether the password was right.
        if account is not None and not account.is_active:
            raise ValidationError(self.error_messages["inactive"], code="inactive")

        self.user_cache = authenticate(self.request, username=username, password=password)
        if self.user_cache is None:
            if account is not None and not account.is_archived:
                self._register_failed_attempt(account)
            raise ValidationError(self.error_messages["invalid_login"], code="invalid_login")

        self.confirm_login_allowed(self.user_cache)
        return self.cleaned_data

    def _register_failed_attempt(self, account):
        User.objects.filter(pk=account.pk).update(failed_login_attempts=F("failed_login_attempts") + 1)
        account.refresh_from_db(fields=["failed_login_attempts"])
        if account.failed_login_attempts >= MAX_FAILED_LOGINS:
            User.objects.filter(pk=account.pk).update(is_active=False)
            raise ValidationError(self.error_messages["inactive"], code="inactive")


class CreateUserForm(BootstrapFormMixin, forms.Form):
    role = forms.ChoiceField(choices=User.ROLE_CHOICES)
    user_id = forms.CharField(
        label="User ID",
        max_length=20,
        required=False,
        help_text="Leave blank to auto-generate. Students start with S. Admins start with A. Lectures start with L. Then 7 digits.",
    )
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)
    # Leave blank to give the new account the default password (changed on first sign-in)
    password = forms.CharField(
        strip=False,
        required=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        help_text="Leave blank to use the default password. The person must change it when they first sign in.",
    )
    department = forms.ChoiceField(choices=Lecture.DEPARTMENTS, required=False)
    office_number = forms.ChoiceField(
        choices=Admin.office_field_choices(),
        required=False,
        help_text="Used for admins.",
    )
    phone_number = PhoneNumberFormField(region="ZA", required=False)
    date_of_birth = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Used for students.",
    )
    enrollment_status = forms.ChoiceField(
        choices=Student.STATUS_CHOICES,
        required=False,
        initial=Student.STATUS_ACTIVE,
        help_text="Used for students.",
    )

    # True when the account will get the default password (blank or typed in)
    used_default_password = False

    def clean_user_id(self):
        return (self.cleaned_data.get("user_id") or "").strip()

    def clean_office_number(self):
        return (self.cleaned_data.get("office_number") or "").strip()

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        user_id = cleaned.get("user_id")

        if role and not user_id:
            cleaned["user_id"] = generate_user_id_for_role(role)
            user_id = cleaned["user_id"]
        elif role and user_id:
            # The ID must fit the role (S student, A admin, L lecture)
            if not is_valid_user_id_for_role(user_id, role):
                self.add_error("user_id", id_rule_text_for_role(role))
            elif (
                User.objects.filter(username=user_id).exists()
                or Student.objects.filter(student_number=user_id).exists()
                or Admin.objects.filter(employee_id=user_id).exists()
                or Lecture.objects.filter(employee_id=user_id).exists()
            ):
                self.add_error("user_id", "User ID is already in use.")

        if role == User.ROLE_STUDENT:
            dob = cleaned.get("date_of_birth")
            if dob and dob > timezone.localdate():
                self.add_error("date_of_birth", "Date of birth cannot be in the future.")
            cleaned["enrollment_status"] = cleaned.get("enrollment_status") or Student.STATUS_ACTIVE
        password = cleaned.get("password")
        self.used_default_password = not password or password == DEFAULT_PASSWORD
        if not password:
            # No password typed: use the default one
            cleaned["password"] = DEFAULT_PASSWORD
        else:
            try:
                validate_password(password, User(username=user_id or "", first_name=cleaned.get("first_name", "")))
            except ValidationError as error:
                self.add_error("password", error)
        return cleaned


class EditUserForm(BootstrapFormMixin, forms.Form):
    """Admin edit of name, email and role details. User ID stays the same."""

    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)
    role = forms.ChoiceField(choices=User.ROLE_CHOICES)
    department = forms.ChoiceField(choices=Lecture.DEPARTMENTS, required=False, help_text="Used for lecturers.")
    office_number = forms.ChoiceField(
        choices=Admin.office_field_choices(),
        required=False,
        help_text="Used for admins.",
    )
    phone_number = PhoneNumberFormField(region="ZA", required=False, help_text="Used for students.")
    date_of_birth = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Used for students.",
    )
    enrollment_status = forms.ChoiceField(
        choices=Student.STATUS_CHOICES,
        required=False,
        help_text="Used for students.",
    )

    def __init__(self, *args, target, acting_user, **kwargs):
        super().__init__(*args, **kwargs)
        self.target = target
        self.acting_user = acting_user
        # Only offer roles that fit the ID (S student, A admin, L lecture)
        allowed = [
            (value, label)
            for value, label in User.ROLE_CHOICES
            if is_valid_user_id_for_role(target.username, value)
        ]
        if not any(value == target.role for value, _ in allowed) and target.role:
            allowed.append((target.role, target.get_role_display()))
        self.fields["role"].choices = allowed
        # Hide the fields that do not apply to a student
        if target.role == User.ROLE_STUDENT:
            del self.fields["department"]
            del self.fields["office_number"]
        else:
            del self.fields["phone_number"]
            del self.fields["date_of_birth"]
            del self.fields["enrollment_status"]
            current_office = ""
            if target.role == User.ROLE_ADMIN:
                profile = Admin.objects.filter(user=target).first()
                current_office = profile.office_number if profile else ""
            self.fields["office_number"].choices = Admin.office_field_choices(current_office)

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip()
        return email

    def clean_role(self):
        role = self.cleaned_data["role"]
        target = self.target
        if role == target.role:
            return role
        if not is_valid_user_id_for_role(target.username, role):
            raise ValidationError(id_rule_text_for_role(role))
        if target.pk == self.acting_user.pk:
            raise ValidationError("You cannot change your own role.")
        if target.role == User.ROLE_ADMIN and target.is_active:
            others = User.objects.filter(role=User.ROLE_ADMIN, is_active=True).exclude(pk=target.pk)
            if not others.exists():
                raise ValidationError("This is the last active admin, so the role cannot be changed.")
        if target.role == User.ROLE_LECTURER:
            lecturer = Lecture.objects.filter(user=target).first()
            if lecturer and (
                lecturer.courses.exists() or lecturer.recorded_marks.exists() or lecturer.conduct_entries.exists()
            ):
                raise ValidationError(
                    "This lecturer still has courses, marks or conduct entries linked to them, "
                    "so the role cannot be changed."
                )
        return role

    def clean_date_of_birth(self):
        dob = self.cleaned_data.get("date_of_birth")
        if dob and dob > timezone.localdate():
            raise ValidationError("Date of birth cannot be in the future.")
        return dob


class SearchForm(BootstrapFormMixin, forms.Form):
    """GET filters for system search."""

    ENTITY_STUDENT = "student"
    ENTITY_LECTURER = "lecturer"
    ENTITY_COURSE = "course"
    ENTITY_CHOICES = [
        (ENTITY_STUDENT, "Students"),
        (ENTITY_LECTURER, "Lecturers"),
        (ENTITY_COURSE, "Courses"),
    ]
    ENROLMENT_CHOICES = [
        ("", "Any"),
        ("enrolled", "Enrolled"),
        ("not_enrolled", "Not enrolled"),
    ]
    ARCHIVED_CHOICES = [
        ("", "Hide archived"),
        ("include", "Include archived"),
        ("only", "Archived only"),
    ]
    ROLE_FILTER_CHOICES = [("", "Any")] + list(User.ROLE_CHOICES)

    q = forms.CharField(label="Search text", required=False, max_length=100)
    entity = forms.ChoiceField(label="Look for", choices=ENTITY_CHOICES, required=False)
    role = forms.ChoiceField(label="Role", choices=ROLE_FILTER_CHOICES, required=False)
    department = forms.ChoiceField(
        label="Department",
        choices=[("", "Any")] + list(Lecture.DEPARTMENTS),
        required=False,
    )
    course = forms.ModelChoiceField(
        label="Course",
        queryset=Course.objects.none(),
        required=False,
        to_field_name="course_code",
        empty_label="Any",
    )
    enrolment = forms.ChoiceField(label="Enrolment status", choices=ENROLMENT_CHOICES, required=False)
    att_min = forms.DecimalField(
        label="Attendance from %",
        required=False,
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
    )
    att_max = forms.DecimalField(
        label="Attendance to %",
        required=False,
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
    )
    mark_min = forms.DecimalField(
        label="Mark from %",
        required=False,
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
    )
    mark_max = forms.DecimalField(
        label="Mark to %",
        required=False,
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
    )
    archived = forms.ChoiceField(label="Archived records", choices=ARCHIVED_CHOICES, required=False)

    def __init__(self, *args, courses=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = courses if courses is not None else Course.objects.all().order_by("course_code")
        self.fields["q"].widget.attrs.setdefault("placeholder", "Name, ID or course code")

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_entity(self):
        return self.cleaned_data.get("entity") or self.ENTITY_STUDENT

    def clean(self):
        cleaned = super().clean()
        att_min = cleaned.get("att_min")
        att_max = cleaned.get("att_max")
        mark_min = cleaned.get("mark_min")
        mark_max = cleaned.get("mark_max")
        if att_min is not None and att_max is not None and att_min > att_max:
            self.add_error("att_max", "The attendance upper bound cannot be below the lower bound.")
        if mark_min is not None and mark_max is not None and mark_min > mark_max:
            self.add_error("mark_max", "The mark upper bound cannot be below the lower bound.")
        return cleaned


class StudentSearchForm(BootstrapFormMixin, forms.Form):
    """Student directory. Three filters, no admin tools."""

    q = forms.CharField(label="Search text", required=False, max_length=100)
    course = forms.ModelChoiceField(
        label="Course",
        queryset=Course.objects.none(),
        required=False,
        to_field_name="course_code",
        empty_label="Any",
    )
    enrollment_status = forms.ChoiceField(
        label="Enrolment status",
        required=False,
        choices=[("", "Any")] + list(Student.STATUS_CHOICES),
    )

    def __init__(self, *args, courses=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["course"].queryset = courses if courses is not None else Course.objects.none()
        self.fields["q"].widget.attrs.setdefault("placeholder", "Name or User ID")

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()


class AuditLogFilterForm(BootstrapFormMixin, forms.Form):
    date_from = forms.DateField(label="From", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label="To", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    user_id = forms.CharField(label="User ID", required=False, max_length=20)
    action = forms.ChoiceField(
        label="Action",
        required=False,
        choices=[("", "All actions")] + list(AuditLog.ACTION_CHOICES),
    )

    def clean_user_id(self):
        return (self.cleaned_data.get("user_id") or "").strip()

    def clean(self):
        cleaned = super().clean()
        date_from = cleaned.get("date_from")
        date_to = cleaned.get("date_to")
        if date_from and date_to and date_from > date_to:
            self.add_error("date_to", "The end date cannot be before the start date.")
        return cleaned


class CourseForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ["course_code", "course_name", "credits", "max_capacity"]

    def clean_course_code(self):
        # Course codes are saved in capitals with no spaces around them
        return (self.cleaned_data.get("course_code") or "").strip().upper()


class EditCourseForm(BootstrapFormMixin, forms.ModelForm):
    """Admin edit of an existing course. The code is the primary key, so it stays read-only."""

    class Meta:
        model = Course
        fields = ["course_name", "credits", "max_capacity", "lecture"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["lecture"].required = False
        self.fields["lecture"].queryset = Lecture.objects.select_related("user").order_by("employee_id")
        self.fields["lecture"].empty_label = "No lecturer"

    def clean_max_capacity(self):
        capacity = self.cleaned_data["max_capacity"]
        if self.instance and self.instance.pk:
            enrolled = self.instance.courses_registerd.count()
            if capacity < enrolled:
                raise ValidationError(
                    f"Capacity cannot be below the current enrolment count ({enrolled})."
                )
        return capacity


class EditStudentForm(BootstrapFormMixin, forms.Form):
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)
    phone_number = PhoneNumberFormField(region="ZA", required=False)
    date_of_birth = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}))
    enrollment_status = forms.ChoiceField(choices=Student.STATUS_CHOICES)

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip()

    def clean_date_of_birth(self):
        dob = self.cleaned_data.get("date_of_birth")
        if dob and dob > timezone.localdate():
            raise ValidationError("Date of birth cannot be in the future.")
        return dob


class ConductFilterForm(BootstrapFormMixin, forms.Form):
    student_number = forms.CharField(label="Student number", required=False, max_length=20)
    date_from = forms.DateField(label="From", required=False, widget=forms.DateInput(attrs={"type": "date"}))
    date_to = forms.DateField(label="To", required=False, widget=forms.DateInput(attrs={"type": "date"}))

    def clean_student_number(self):
        return (self.cleaned_data.get("student_number") or "").strip()

    def clean(self):
        cleaned = super().clean()
        date_from = cleaned.get("date_from")
        date_to = cleaned.get("date_to")
        if date_from and date_to and date_from > date_to:
            self.add_error("date_to", "The end date cannot be before the start date.")
        return cleaned


class StudentProfileForm(BootstrapFormMixin, forms.Form):
    """Limited student self-service: e-mail and phone only."""

    email = forms.EmailField(required=False)
    phone_number = PhoneNumberFormField(region="ZA", required=False)

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip()


class AllocateCourseForm(BootstrapFormMixin, forms.Form):
    course = forms.ModelChoiceField(queryset=Course.objects.all())
    lecturer = forms.ModelChoiceField(queryset=Lecture.objects.select_related("user"), required=False)
    student = forms.ModelChoiceField(queryset=Student.objects.select_related("user"), required=False)

    def clean(self):
        cleaned = super().clean()
        course = cleaned.get("course")
        student = cleaned.get("student")

        if not cleaned.get("lecturer") and not student and not self.errors:
            raise ValidationError("Choose a lecturer, a student, or both.")

        if course and student:
            if Enrollment.objects.filter(student=student, course=course).exists():
                self.add_error("student", "That student is already enrolled in this course.")
            elif course.courses_registerd.count() >= course.max_capacity:
                self.add_error("student", "This course is full.")
        return cleaned


class AssessmentForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Assessment
        fields = ["course", "name", "weight"]

    def __init__(self, *args, lecturer, **kwargs):
        super().__init__(*args, **kwargs)
        # A lecturer can only add assessments to their own courses
        self.fields["course"].queryset = Course.objects.filter(lecture=lecturer)


class MarkEntryForm(BootstrapFormMixin, forms.Form):
    student_number = forms.CharField(max_length=20)
    assessment = forms.ModelChoiceField(queryset=Assessment.objects.none())
    score = forms.DecimalField(
        label="Score",
        min_value=0,
        max_value=100,
        max_digits=5,
        decimal_places=2,
        help_text="A percentage from 0 to 100.",
    )

    def __init__(self, *args, lecturer, **kwargs):
        super().__init__(*args, **kwargs)
        # Only assessments from this lecturer's courses can be marked
        self.fields["assessment"].queryset = Assessment.objects.filter(course__lecture=lecturer).select_related(
            "course"
        )

    def clean(self):
        cleaned = super().clean()
        assessment = cleaned.get("assessment")
        student_number = (cleaned.get("student_number") or "").strip()

        if assessment and student_number:
            student = Student.objects.filter(student_number=student_number).first()
            if student is None:
                self.add_error("student_number", "No student was found with that student number.")
            elif not Enrollment.objects.filter(student=student, course=assessment.course).exists():
                self.add_error("student_number", "That student is not enrolled in this course.")
            else:
                cleaned["student"] = student
        return cleaned


class ConductLogForm(BootstrapFormMixin, forms.Form):
    student_number = forms.CharField(max_length=20)
    points = forms.IntegerField(
        min_value=-CONDUCT_MAX_POINTS_PER_ENTRY,
        max_value=CONDUCT_MAX_POINTS_PER_ENTRY,
        help_text="Use a negative number for a demerit and a positive number for a merit.",
    )
    description = forms.CharField(widget=forms.Textarea(attrs={"rows": 3}))
    action_taken = forms.CharField(max_length=100, required=False)

    def __init__(self, *args, lecturer, **kwargs):
        super().__init__(*args, **kwargs)
        self.lecturer = lecturer

    def clean_points(self):
        points = self.cleaned_data["points"]
        if points == 0:
            raise ValidationError("Enter a number of points that is not zero.")
        return points

    def clean(self):
        cleaned = super().clean()
        student_number = (cleaned.get("student_number") or "").strip()
        if student_number:
            student = Student.objects.filter(student_number=student_number).first()
            if student is None:
                self.add_error("student_number", "No student was found with that student number.")
            elif not Enrollment.objects.filter(student=student, course__lecture=self.lecturer).exists():
                # Lecturers can only log conduct for students in their own courses
                self.add_error("student_number", "That student is not in any of your courses.")
            else:
                cleaned["student"] = student
        return cleaned


class BulkMarkEntryForm(BootstrapFormMixin, forms.Form):
    """One mark box per enrolled student. Blank leaves an existing mark alone."""

    FIELD_PREFIX = "mark_"

    def __init__(self, *args, students, existing=None, **kwargs):
        super().__init__(*args, **kwargs)
        existing = existing or {}
        self.students = list(students)
        for student in self.students:
            name = self.field_name(student)
            self.fields[name] = forms.DecimalField(
                required=False,
                min_value=ASSESSMENT_MIN_MARK,
                max_value=ASSESSMENT_MAX_MARK,
                max_digits=5,
                decimal_places=2,
                label=student.user.get_full_name() or student.student_number,
                widget=forms.NumberInput(
                    attrs={
                        "class": "form-control",
                        "min": str(ASSESSMENT_MIN_MARK),
                        "max": str(ASSESSMENT_MAX_MARK),
                        "step": "0.01",
                        "inputmode": "decimal",
                    }
                ),
            )
            if student.student_number in existing:
                self.initial[name] = existing[student.student_number]

    @classmethod
    def field_name(cls, student):
        return f"{cls.FIELD_PREFIX}{student.student_number}"

    def entered_marks(self):
        """Return {student_number: Decimal} for every box that was filled in."""
        marks = {}
        for student in self.students:
            value = self.cleaned_data.get(self.field_name(student))
            if value is not None:
                marks[student.student_number] = value
        return marks


class AttendanceRegisterForm(forms.Form):
    """Register date plus Present / Late / Absent / Excused per enrolled student."""

    FIELD_PREFIX = "status_"

    class_date = forms.DateField(widget=forms.DateInput(attrs={"type": "date", "class": "form-control"}))

    def __init__(self, *args, students, existing=None, **kwargs):
        super().__init__(*args, **kwargs)
        existing = existing or {}
        self.students = list(students)
        for student in self.students:
            name = self.field_name(student)
            self.fields[name] = forms.ChoiceField(
                choices=Attendance.STATUS,
                label=student.user.get_full_name() or student.student_number,
                widget=forms.RadioSelect(attrs={"class": "btn-check"}),
                error_messages={"required": "Choose a status for this student."},
            )
            # Students with no record for the date start as Present, so the lecturer only marks exceptions
            self.initial[name] = existing.get(student.student_number, Attendance.STATUS_PRESENT)

    @classmethod
    def field_name(cls, student):
        return f"{cls.FIELD_PREFIX}{student.student_number}"

    def clean_class_date(self):
        class_date = self.cleaned_data["class_date"]
        if class_date > timezone.localdate():
            raise ValidationError("Attendance cannot be taken for a future date.")
        return class_date

    def statuses(self):
        """Return {student_number: status letter} for every student."""
        return {
            student.student_number: self.cleaned_data[self.field_name(student)]
            for student in self.students
            if self.field_name(student) in self.cleaned_data
        }


class ForcePasswordChangeForm(BootstrapFormMixin, forms.Form):
    """Replace the default password. New password cannot be the default again."""

    new_password1 = forms.CharField(
        label="New password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )
    new_password2 = forms.CharField(
        label="Confirm new password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("new_password1")
        password2 = cleaned.get("new_password2")
        if password1 and password2:
            if password1 != password2:
                self.add_error("new_password2", "The two passwords do not match.")
            elif password1 == DEFAULT_PASSWORD:
                self.add_error("new_password1", "Choose a password that is different from the default password.")
            else:
                try:
                    validate_password(password1, self.user)
                except ValidationError as error:
                    self.add_error("new_password1", error)
        return cleaned

    def save(self):
        self.user.set_password(self.cleaned_data["new_password1"])
        self.user.save(update_fields=["password"])
        return self.user


class ForgotPasswordForm(BootstrapFormMixin, forms.Form):
    """Public form: look up an account by User ID and send Django's reset e-mail if it exists."""

    user_id = forms.CharField(label="User ID", max_length=20)

    def clean_user_id(self):
        return (self.cleaned_data.get("user_id") or "").strip()

    def save(self, request):
        user_id = self.cleaned_data["user_id"]
        user = User.objects.filter(username=user_id, is_active=True, is_archived=False).first()
        if user is None or not user.email or not user.has_usable_password():
            return
        reset = PasswordResetForm({"email": user.email})
        if reset.is_valid():
            reset.save(
                request=request,
                use_https=request.is_secure(),
                email_template_name="auth/password_reset_email.txt",
                subject_template_name="auth/password_reset_subject.txt",
            )


class ResetPasswordForm(BootstrapFormMixin, SetPasswordForm):
    def clean_new_password1(self):
        password = self.cleaned_data.get("new_password1")
        if password == DEFAULT_PASSWORD:
            raise ValidationError("Choose a password that is different from the default password.")
        return password
