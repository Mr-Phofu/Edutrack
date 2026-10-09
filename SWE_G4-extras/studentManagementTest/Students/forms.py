from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from phonenumber_field.formfields import PhoneNumberField as PhoneNumberFormField

from .models import Assessment, Course, Enrollment, Lecture, Student, User
from .utils import (
    CONDUCT_MAX_POINTS_PER_ENTRY,
    id_rule_text_for_role,
    is_valid_staff_id,
    is_valid_student_number,
    is_valid_user_id_for_role,
)


class BootstrapFormMixin:
    # Gives every field the Bootstrap class so templates do not have to
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            css_class = "form-select" if isinstance(field.widget, forms.Select) else "form-control"
            field.widget.attrs.setdefault("class", css_class)


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    username = forms.CharField(label="User ID", widget=forms.TextInput(attrs={"autocomplete": "username"}))
    password = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def clean_username(self):
        user_id = (self.cleaned_data.get("username") or "").strip()
        # Reject IDs that fit neither the student shape nor the staff shape
        if not (is_valid_student_number(user_id) or is_valid_staff_id(user_id)):
            raise ValidationError(
                "Student IDs are 9 digits starting with 4 or 5. "
                "Lecturer and admin IDs are 8 digits starting with 2 or 3."
            )
        return user_id


class CreateUserForm(BootstrapFormMixin, forms.Form):
    role = forms.ChoiceField(choices=User.ROLE_CHOICES)
    user_id = forms.CharField(label="User ID", max_length=20)
    first_name = forms.CharField(max_length=150, required=False)
    last_name = forms.CharField(max_length=150, required=False)
    email = forms.EmailField(required=False)
    password = forms.CharField(strip=False, widget=forms.PasswordInput)
    department = forms.ChoiceField(choices=Lecture.DEPARTMENTS, required=False)
    office_number = forms.CharField(max_length=20, required=False)
    phone_number = PhoneNumberFormField(region="ZA", required=False)

    def clean_user_id(self):
        return (self.cleaned_data.get("user_id") or "").strip()

    def clean(self):
        cleaned = super().clean()
        role = cleaned.get("role")
        user_id = cleaned.get("user_id")

        if role and user_id:
            # The ID must fit the role (students 4/5, staff 2/3)
            if not is_valid_user_id_for_role(user_id, role):
                self.add_error("user_id", id_rule_text_for_role(role))
            elif User.objects.filter(username=user_id).exists():
                self.add_error("user_id", "That User ID is already in use.")

        password = cleaned.get("password")
        if password:
            try:
                validate_password(password, User(username=user_id or "", first_name=cleaned.get("first_name", "")))
            except ValidationError as error:
                self.add_error("password", error)
        return cleaned


class CourseForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Course
        fields = ["course_code", "course_name", "credits", "max_capacity"]

    def clean_course_code(self):
        # Course codes are saved in capitals with no spaces around them
        return (self.cleaned_data.get("course_code") or "").strip().upper()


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
    percentage = forms.DecimalField(min_value=0, max_value=100, max_digits=5, decimal_places=2)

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
