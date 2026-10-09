from urllib.parse import urlencode

from django.contrib import messages
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from ..decorators import admin_required
from ..forms import AllocateCourseForm, CourseForm, CreateUserForm
from ..models import Admin, AssessmentMark, Attendance, Course, Enrollment, Lecture, Student, User


@admin_required
def admin_dashboard(request):
    """
    # This section allows for: Giving an admin a quick overview of the system, with the number of students, lecturers, courses, enrolments and recorded marks. Only admins can open it.
    """
    context = {
        "student_count": Student.objects.count(),
        "lecturer_count": Lecture.objects.count(),
        "course_count": Course.objects.count(),
        "enrollment_count": Enrollment.objects.count(),
        "mark_count": AssessmentMark.objects.count(),
        "unassigned_courses": Course.objects.filter(lecture__isnull=True).count(),
    }
    return render(request, "analytics/dashboard.html", context)


@admin_required
@require_http_methods(["GET", "POST"])
def create_user_view(request):
    """
    # This section allows for: Letting an admin create a new student, lecturer or admin account. Student IDs are 9 digits starting with 4 or 5, and lecturer or admin IDs are 8 digits starting with 2 or 3, so an ID can never be given the wrong role. Only admins can open it.
    """
    form = CreateUserForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        role = data["role"]
        user_id = data["user_id"]

        # Create the login account and its profile together, or not at all
        with transaction.atomic():
            user = User.objects.create_user(
                username=user_id,
                email=data["email"] or f"{user_id}@edutrack.ac.za",
                password=data["password"],
                first_name=data["first_name"],
                last_name=data["last_name"],
                role=role,
                is_staff=(role == User.ROLE_ADMIN),
            )
            if role == User.ROLE_ADMIN:
                Admin.objects.create(user=user, employee_id=user_id, office_number=data["office_number"])
            elif role == User.ROLE_LECTURER:
                Lecture.objects.create(user=user, employee_id=user_id, department=data["department"] or "FNAS")
            else:
                Student.objects.create(user=user, student_number=user_id, phone_number=data["phone_number"] or "")

        messages.success(request, f"Created {role} account {user_id}.")
        return redirect("admin_dashboard")

    return render(request, "students/registration.html", {"form": form})


def _course_catalog_context(course_form, confirm_delete=""):
    # Everything the Academics page (course cards, add-course form and delete warnings) needs
    courses = (
        Course.objects.select_related("lecture", "lecture__user")
        .annotate(
            enrolled_count=Count("courses_registerd", distinct=True),
            assessment_count=Count("assessments", distinct=True),
            mark_count=Count("assessments__marks", distinct=True),
            attendance_count=Count("courses_attended", distinct=True),
        )
        .order_by("course_code")
    )
    return {
        "courses": courses,
        "course_form": course_form,
        # Set when a delete was stopped because it needs the admin to confirm first
        "confirm_delete": confirm_delete,
    }


@admin_required
def course_list(request):
    """
    # This section allows for: Showing an admin every course with its lecturer and how many students are enrolled, ready for allocating or deleting. Only admins can open it.
    """
    # Only accept a confirm_delete code that belongs to a real course
    confirm_delete = request.GET.get("confirm_delete", "")
    if not Course.objects.filter(pk=confirm_delete).exists():
        confirm_delete = ""
    context = _course_catalog_context(CourseForm(), confirm_delete)
    return render(request, "courses/catalog.html", context)


@admin_required
@require_http_methods(["GET", "POST"])
def create_course_view(request):
    """
    # This section allows for: Letting an admin add a new course with its code, name, credits and maximum class size. Only admins can open it.
    """
    form = CourseForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        course = form.save()
        messages.success(request, f"Created course {course.course_code}.")
        return redirect("course_list")

    return render(request, "courses/catalog.html", _course_catalog_context(form))


@admin_required
@require_http_methods(["GET", "POST"])
def allocate_course_view(request):
    """
    # This section allows for: Letting an admin give a course to a lecturer, enrol a student in a course, or do both at once. A course cannot go over its maximum class size. Only admins can open it.
    """
    form = AllocateCourseForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        course = form.cleaned_data["course"]
        lecturer = form.cleaned_data["lecturer"]
        student = form.cleaned_data["student"]

        with transaction.atomic():
            if lecturer:
                course.lecture = lecturer
                course.save(update_fields=["lecture"])
                messages.success(request, f"Assigned lecturer {lecturer.employee_id} to {course.course_code}.")
            if student:
                Enrollment.objects.create(student=student, course=course)
                messages.success(request, f"Enrolled {student.student_number} in {course.course_code}.")
        return redirect("course_list")

    return render(request, "teachers/assign_course.html", {"form": form})


@admin_required
@require_POST
def delete_course_view(request, course_id):
    """
    # This section allows for: Letting an admin delete a course. If students are enrolled (or marks or attendance already exist), nothing is deleted until the admin confirms by sending confirm=yes, because their marks and attendance for that course are deleted too. Only admins can use it, and only with a POST request.
    """
    course = get_object_or_404(Course, pk=course_id)

    enrolled_count = course.courses_registerd.count()
    mark_count = AssessmentMark.objects.filter(assessment__course=course).count()
    attendance_count = course.courses_attended.count()
    has_student_data = enrolled_count or mark_count or attendance_count

    # Stop and ask first if deleting would throw away student records
    if has_student_data and request.POST.get("confirm") != "yes":
        messages.warning(
            request,
            f"{course.course_code} has {enrolled_count} enrolled student(s), {mark_count} mark(s) and "
            f"{attendance_count} attendance record(s). Deleting it will remove all of them. "
            "Confirm to delete.",
        )
        return redirect(f"{reverse('course_list')}?{urlencode({'confirm_delete': course.course_code})}")

    label = str(course)
    with transaction.atomic():
        # Remove the student records first, then the course itself
        AssessmentMark.objects.filter(assessment__course=course).delete()
        Attendance.objects.filter(course=course).delete()
        course.delete()

    if has_student_data:
        messages.success(
            request,
            f"Deleted {label} with {enrolled_count} enrolment(s), {mark_count} mark(s) "
            f"and {attendance_count} attendance record(s).",
        )
    else:
        messages.success(request, f"Deleted {label}.")
    return redirect("course_list")
