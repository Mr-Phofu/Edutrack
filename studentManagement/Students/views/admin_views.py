from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.http import JsonResponse
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from ..audit import log_action
from ..decorators import admin_required
from ..retention import maybe_run_auto_archive
from ..forms import AllocateCourseForm, CourseForm, CreateUserForm, EditCourseForm, ForcePasswordChangeForm
from ..reports import institutional_report
from ..utils import DEFAULT_PASSWORD, generate_user_id_for_role
from ..models import Admin, AssessmentMark, Attendance, AuditLog, Course, Enrollment, Lecture, Student, User


@admin_required
def admin_dashboard(request):
    # Once a day, and only when AUTO_ARCHIVE is on. Tests leave it off.
    maybe_run_auto_archive()
    overview = institutional_report()
    context = {
        "student_count": Student.objects.filter(user__is_archived=False).count(),
        "lecturer_count": Lecture.objects.filter(user__is_archived=False).count(),
        "course_count": Course.objects.filter(is_archived=False).count(),
        "enrollment_count": Enrollment.objects.count(),
        "mark_count": AssessmentMark.objects.count(),
        "unassigned_courses": Course.objects.filter(lecture__isnull=True, is_archived=False).count(),
        "at_risk_count": len(overview["at_risk"]),
        "overall_average": overview["overall_average"],
        "admin_chart": {
            "labels": overview["chart_labels"],
            "averages": overview["chart_averages"],
            "pass_rates": overview["chart_pass_rates"],
        },
    }
    return render(request, "analytics/dashboard.html", context)


@login_required
@admin_required
@require_http_methods(["GET", "POST"])
def create_user(request):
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
                Admin.objects.create(user=user, employee_id=user_id, office_number=data.get("office_number", ""))
            elif role == User.ROLE_LECTURER:
                Lecture.objects.create(user=user, employee_id=user_id, department=data["department"] or "FNAS")
            else:
                Student.objects.create(
                    user=user,
                    student_number=user_id,
                    phone_number=data["phone_number"] or "",
                    date_of_birth=data.get("date_of_birth"),
                    enrollment_status=data.get("enrollment_status") or Student.STATUS_ACTIVE,
                )

        log_action(
            request,
            AuditLog.ACTION_USER_CREATE,
            target=user,
            details=f"Created {role} account {user_id}.",
        )
        if form.used_default_password:
            messages.success(
                request,
                f"Created {role} account {user_id} with the default password. "
                "They will be asked to choose a new password when they first sign in.",
            )
        else:
            messages.success(request, f"Created {role} account {user_id}.")
        return redirect("admin_dashboard")

    return render(request, "students/registration.html", {"form": form})


@login_required
@admin_required
@require_GET
def generate_user_id(request):
    # A, L or S plus 7 digits that are not already taken.
    role = (request.GET.get("role") or "").strip()
    if role not in dict(User.ROLE_CHOICES):
        return JsonResponse({"error": "Pick a role first."}, status=400)
    return JsonResponse({"user_id": generate_user_id_for_role(role)})


@login_required
@require_http_methods(["GET", "POST"])
def force_password_change(request):
    user = request.user

    # Only people who still have the default password need this page
    if not user.check_password(DEFAULT_PASSWORD):
        return redirect("dashboard_redirect")

    form = ForcePasswordChangeForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        # Changing the password normally signs the person out; this keeps their session alive
        update_session_auth_hash(request, user)
        log_action(request, AuditLog.ACTION_PASSWORD_CHANGE, target=user, details="Forced password change.")
        messages.success(request, "Your password has been changed.")
        return redirect("dashboard_redirect")

    return render(
        request,
        "auth/force_password_change.html",
        {"form": form, "forced_reset_password": DEFAULT_PASSWORD},
    )


def _course_catalog_context(course_form, confirm_delete=""):
    # Everything the Academics page (course cards, add-course form and delete warnings) needs
    courses = (
        Course.objects.filter(is_archived=False)
        .select_related("lecture", "lecture__user")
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
    # Only accept a confirm_delete code that belongs to a real course
    confirm_delete = request.GET.get("confirm_delete", "")
    if not Course.objects.filter(pk=confirm_delete).exists():
        confirm_delete = ""
    context = _course_catalog_context(CourseForm(), confirm_delete)
    return render(request, "courses/catalog.html", context)


@admin_required
@require_http_methods(["GET", "POST"])
def create_course_view(request):
    form = CourseForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        course = form.save()
        log_action(request, AuditLog.ACTION_COURSE_CREATE, target=course, details=f"Created course {course.course_code}.")
        messages.success(request, f"Created course {course.course_code}.")
        return redirect("course_list")

    return render(request, "courses/catalog.html", _course_catalog_context(form))


@login_required
@admin_required
@require_http_methods(["GET", "POST"])
def edit_course_view(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    form = EditCourseForm(request.POST or None, instance=course)
    if request.method == "POST" and form.is_valid():
        form.save()
        log_action(
            request,
            AuditLog.ACTION_COURSE_EDIT,
            target=course,
            details=f"Edited course {course.course_code}.",
        )
        messages.success(request, f"Saved changes to {course.course_code}.")
        return redirect("course_list")
    enrolled_count = course.courses_registerd.count()
    return render(
        request,
        "courses/edit.html",
        {"form": form, "course": course, "enrolled_count": enrolled_count},
    )


@admin_required
@require_http_methods(["GET", "POST"])
def allocate_course_view(request):
    form = AllocateCourseForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        course = form.cleaned_data["course"]
        lecturer = form.cleaned_data["lecturer"]
        student = form.cleaned_data["student"]

        with transaction.atomic():
            if lecturer:
                course.lecture = lecturer
                course.save(update_fields=["lecture"])
                log_action(
                    request,
                    AuditLog.ACTION_COURSE_ASSIGN,
                    target=course,
                    details=f"Assigned lecturer {lecturer.employee_id} to {course.course_code}.",
                )
                messages.success(request, f"Assigned lecturer {lecturer.employee_id} to {course.course_code}.")
            if student:
                Enrollment.objects.create(student=student, course=course)
                log_action(
                    request,
                    AuditLog.ACTION_ENROLMENT_ADD,
                    target=student,
                    details=f"Enrolled {student.student_number} in {course.course_code}.",
                )
                messages.success(request, f"Enrolled {student.student_number} in {course.course_code}.")
        return redirect("course_list")

    return render(request, "teachers/assign_course.html", {"form": form})


@admin_required
@require_POST
def delete_course_view(request, course_id):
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
    course_code = course.course_code
    with transaction.atomic():
        # Remove the student records first, then the course itself
        AssessmentMark.objects.filter(assessment__course=course).delete()
        Attendance.objects.filter(course=course).delete()
        course.delete()
    log_action(
        request,
        AuditLog.ACTION_COURSE_DELETE,
        target_type="Course",
        target_id=course_code,
        details=f"Deleted {label}.",
    )

    if has_student_data:
        messages.success(
            request,
            f"Deleted {label} with {enrolled_count} enrolment(s), {mark_count} mark(s) "
            f"and {attendance_count} attendance record(s).",
        )
    else:
        messages.success(request, f"Deleted {label}.")
    return redirect("course_list")
