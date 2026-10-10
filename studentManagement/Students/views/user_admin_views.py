"""Admin account management: list, edit, deactivate / reactivate, delete and password reset."""

from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from ..audit import log_action
from ..decorators import admin_required
from ..forms import EditStudentForm, EditUserForm
from ..models import Admin, AuditLog, Lecture, Student, User
from ..utils import DEFAULT_PASSWORD
from ..viewhelpers import paginate, redirect_with_filters

USER_LIST_PAGE_SIZE = 20


def _active_admin_count_without(user):
    # How many other admins could still sign in if this account disappeared
    return User.objects.filter(role=User.ROLE_ADMIN, is_active=True).exclude(pk=user.pk).count()


def _is_last_active_admin(user):
    return user.role == User.ROLE_ADMIN and user.is_active and _active_admin_count_without(user) == 0


def _profile_details(user):
    # One short text for the list: department, office number or phone number
    if user.role == User.ROLE_LECTURER:
        profile = Lecture.objects.filter(user=user).first()
        return profile.get_department_display() if profile else ""
    if user.role == User.ROLE_ADMIN:
        profile = Admin.objects.filter(user=user).first()
        return profile.get_office_number_display() if profile else ""
    if user.role == User.ROLE_STUDENT:
        profile = Student.objects.filter(user=user).first()
        return str(profile.phone_number or "") if profile else ""
    return ""


@login_required
@admin_required
@require_http_methods(["GET"])
def admin_user_list(request):
    search_text = (request.GET.get("q") or "").strip()
    role = (request.GET.get("role") or "").strip()
    status = (request.GET.get("status") or "").strip()

    users = User.objects.all().order_by("username")
    if status == "archived":
        users = users.filter(is_archived=True)
    else:
        users = users.filter(is_archived=False)
    if search_text:
        users = users.filter(
            Q(username__icontains=search_text)
            | Q(first_name__icontains=search_text)
            | Q(last_name__icontains=search_text)
            | Q(email__icontains=search_text)
        )
    if role in dict(User.ROLE_CHOICES):
        users = users.filter(role=role)
    else:
        role = ""
    if status == "active":
        users = users.filter(is_active=True)
    elif status == "inactive":
        users = users.filter(is_active=False)
    else:
        status = ""

    page_obj, querystring = paginate(request, users, USER_LIST_PAGE_SIZE)
    rows = [
        {
            "user": user,
            "is_self": user.pk == request.user.pk,
            "is_last_admin": _is_last_active_admin(user),
        }
        for user in page_obj
    ]
    return render(
        request,
        "accounts/user_list.html",
        {
            "rows": rows,
            "page_obj": page_obj,
            "querystring": querystring,
            "search_text": search_text,
            "selected_role": role,
            "selected_status": status,
            "role_choices": User.ROLE_CHOICES,
            "default_password": DEFAULT_PASSWORD,
        },
    )


def _initial_for(user):
    initial = {
        "first_name": user.first_name,
        "last_name": user.last_name,
        "email": user.email,
        "role": user.role,
    }
    if user.role == User.ROLE_LECTURER:
        profile = Lecture.objects.filter(user=user).first()
        initial["department"] = profile.department if profile else "FNAS"
    elif user.role == User.ROLE_ADMIN:
        profile = Admin.objects.filter(user=user).first()
        initial["office_number"] = profile.office_number if profile else ""
    elif user.role == User.ROLE_STUDENT:
        profile = Student.objects.filter(user=user).first()
        initial["phone_number"] = profile.phone_number if profile else ""
        initial["date_of_birth"] = profile.date_of_birth if profile else None
        initial["enrollment_status"] = profile.enrollment_status if profile else Student.STATUS_ACTIVE
    return initial


def _switch_role(user, new_role, data):
    # Swap the Admin / Lecture profile for the new role. The User ID stays the same.
    user_id = user.username
    if user.role == User.ROLE_ADMIN:
        Admin.objects.filter(user=user).delete()
    elif user.role == User.ROLE_LECTURER:
        Lecture.objects.filter(user=user).delete()
    user.role = new_role
    user.is_staff = new_role == User.ROLE_ADMIN
    if new_role != User.ROLE_ADMIN:
        user.is_superuser = False
    user.save(update_fields=["role", "is_staff", "is_superuser"])
    if new_role == User.ROLE_ADMIN:
        Admin.objects.create(user=user, employee_id=user_id, office_number=data.get("office_number", ""))
    elif new_role == User.ROLE_LECTURER:
        Lecture.objects.create(user=user, employee_id=user_id, department=data.get("department") or "FNAS")


@login_required
@admin_required
@require_http_methods(["GET", "POST"])
def admin_edit_user(request, user_id):
    target = get_object_or_404(User, username=user_id)
    form = EditUserForm(
        request.POST or None,
        initial=_initial_for(target),
        target=target,
        acting_user=request.user,
    )

    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic():
            target.first_name = data["first_name"]
            target.last_name = data["last_name"]
            target.email = data["email"] or f"{target.username}@edutrack.ac.za"
            target.save(update_fields=["first_name", "last_name", "email"])

            new_role = data["role"]
            if new_role != target.role:
                _switch_role(target, new_role, data)
            elif target.role == User.ROLE_LECTURER:
                Lecture.objects.filter(user=target).update(department=data.get("department") or "FNAS")
            elif target.role == User.ROLE_ADMIN:
                Admin.objects.filter(user=target).update(office_number=data.get("office_number", ""))
            elif target.role == User.ROLE_STUDENT:
                Student.objects.filter(user=target).update(
                    phone_number=data.get("phone_number") or "",
                    date_of_birth=data.get("date_of_birth"),
                    enrollment_status=data.get("enrollment_status") or Student.STATUS_ACTIVE,
                )
        log_action(
            request,
            AuditLog.ACTION_USER_EDIT,
            target=target,
            details=f"Edited account {target.username} (role {target.role}).",
        )
        messages.success(request, f"Saved changes to account {target.username}.")
        return redirect("admin_user_list")

    return render(
        request,
        "accounts/user_edit.html",
        {"form": form, "target": target, "is_self": target.pk == request.user.pk},
    )


@login_required
@admin_required
@require_http_methods(["GET", "POST"])
def admin_edit_student(request, student_number):
    student = get_object_or_404(Student.objects.select_related("user"), student_number=student_number)
    initial = {
        "first_name": student.user.first_name,
        "last_name": student.user.last_name,
        "email": student.user.email,
        "phone_number": student.phone_number,
        "date_of_birth": student.date_of_birth,
        "enrollment_status": student.enrollment_status,
    }
    form = EditStudentForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        with transaction.atomic():
            student.user.first_name = data["first_name"]
            student.user.last_name = data["last_name"]
            student.user.email = data["email"] or f"{student.student_number}@edutrack.ac.za"
            student.user.save(update_fields=["first_name", "last_name", "email"])
            student.phone_number = data.get("phone_number") or ""
            student.date_of_birth = data.get("date_of_birth")
            student.enrollment_status = data["enrollment_status"]
            student.save()
        log_action(
            request,
            AuditLog.ACTION_USER_EDIT,
            target=student.user,
            details=f"Edited student profile {student.student_number}.",
        )
        messages.success(request, f"Saved changes to student {student.student_number}.")
        return redirect("admin_user_list")

    confirm_delete = request.GET.get("confirm_delete", "")
    if confirm_delete != student.student_number:
        confirm_delete = ""
    return render(
        request,
        "students/edit_student.html",
        {"form": form, "student": student, "confirm_delete": confirm_delete},
    )


@login_required
@admin_required
@require_POST
def admin_delete_student(request, student_number):
    student = get_object_or_404(Student.objects.select_related("user"), student_number=student_number)
    enrolled_count = student.enrollment.count()
    mark_count = student.assessment_marks.count()
    attendance_count = student.attendance.count()
    conduct_count = student.disciplinary_records.count()
    has_related = enrolled_count or mark_count or attendance_count or conduct_count

    conduct_label = "entry" if conduct_count == 1 else "entries"
    related_summary = (
        f"{enrolled_count} enrolment(s), {mark_count} mark(s), "
        f"{attendance_count} attendance record(s) and {conduct_count} conduct {conduct_label}"
    )
    if has_related and request.POST.get("confirm") != "yes":
        messages.warning(
            request,
            f"{student.student_number} has {related_summary}. "
            "Deleting the student will remove all of them. Confirm to delete.",
        )
        return redirect(
            f"{reverse('admin_edit_student', args=[student.student_number])}"
            f"?{urlencode({'confirm_delete': student.student_number})}"
        )

    label = str(student)
    username = student.user.username
    with transaction.atomic():
        # The login account owns the student profile; deleting it also removes enrolments, marks,
        # attendance and conduct rows that cascade from the student.
        student.user.delete()
    log_action(
        request,
        AuditLog.ACTION_USER_DELETE,
        target_type="Student",
        target_id=student_number,
        details=f"Deleted student {label} (account {username}).",
    )
    if has_related:
        messages.success(request, f"Deleted {label} with {related_summary}.")
    else:
        messages.success(request, f"Deleted {label}.")
    return redirect("admin_user_list")


@login_required
@admin_required
@require_POST
def admin_toggle_active(request, user_id):
    target = get_object_or_404(User, username=user_id)
    wants_active = request.POST.get("action") == "activate"

    if not wants_active:
        if target.pk == request.user.pk:
            messages.error(request, "You cannot deactivate your own account.")
            return redirect_with_filters("admin_user_list", request.POST.get("qs", ""))
        if _is_last_active_admin(target):
            messages.error(request, "You cannot deactivate the last active admin.")
            return redirect_with_filters("admin_user_list", request.POST.get("qs", ""))

    if target.is_active == wants_active:
        messages.info(request, f"Account {target.username} is already {'active' if wants_active else 'deactivated'}.")
    else:
        target.is_active = wants_active
        update_fields = ["is_active"]
        if wants_active:
            target.failed_login_attempts = 0
            update_fields.append("failed_login_attempts")
        target.save(update_fields=update_fields)
        log_action(
            request,
            AuditLog.ACTION_USER_ACTIVATE if wants_active else AuditLog.ACTION_USER_DEACTIVATE,
            target=target,
            details=f"{'Activated' if wants_active else 'Deactivated'} account {target.username}.",
        )
        if wants_active:
            messages.success(request, f"Reactivated account {target.username}.")
        else:
            messages.success(request, f"Deactivated account {target.username}. They can no longer sign in.")
    return redirect_with_filters("admin_user_list", request.POST.get("qs", ""))


@login_required
@admin_required
@require_POST
def admin_delete_user(request, user_id):
    target = get_object_or_404(User, username=user_id)
    back = request.POST.get("qs", "")

    if target.pk == request.user.pk:
        messages.error(request, "You cannot delete your own account.")
        return redirect_with_filters("admin_user_list", back)
    if _is_last_active_admin(target):
        messages.error(request, "You cannot delete the last active admin.")
        return redirect_with_filters("admin_user_list", back)
    if (request.POST.get("confirm_text") or "").strip() != target.username:
        messages.error(request, f"Nothing was deleted. Type the User ID {target.username} to confirm.")
        return redirect_with_filters("admin_user_list", back)

    label = f"{target.get_role_display() or 'User'} {target.username}"
    username = target.username
    with transaction.atomic():
        target.delete()
    log_action(
        request,
        AuditLog.ACTION_USER_DELETE,
        target_type="User",
        target_id=username,
        details=f"Deleted {label}.",
    )
    messages.success(request, f"Deleted {label} and everything linked to the account.")
    return redirect_with_filters("admin_user_list", back)


@login_required
@admin_required
@require_POST
def admin_reset_password(request, user_id):
    target = get_object_or_404(User, username=user_id)
    back = request.POST.get("qs", "")

    if target.pk == request.user.pk:
        messages.error(request, "You cannot reset your own password here.")
        return redirect_with_filters("admin_user_list", back)

    target.set_password(DEFAULT_PASSWORD)
    target.save(update_fields=["password"])
    log_action(
        request,
        AuditLog.ACTION_PASSWORD_RESET,
        target=target,
        details=f"Reset password for {target.username} to the default.",
    )
    messages.success(
        request,
        f"Password for {target.username} was reset to the default. They must choose a new password when they next sign in.",
    )
    return redirect_with_filters("admin_user_list", back)
