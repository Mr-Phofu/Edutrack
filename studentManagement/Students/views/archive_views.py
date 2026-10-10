"""Admin archive / restore of users and courses (FR11). Records stay in the database."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_POST

from ..audit import log_action
from ..decorators import admin_required
from ..models import AuditLog, Course, User
from ..retention import archive_expired
from ..viewhelpers import paginate
from .user_admin_views import _is_last_active_admin

ARCHIVE_PAGE_SIZE = 20


def _set_archived(record, archived):
    record.is_archived = archived
    record.archived_at = timezone.now() if archived else None
    record.save(update_fields=["is_archived", "archived_at"])


@login_required
@admin_required
@require_http_methods(["GET"])
def admin_archive(request):
    # Same job as `python manage.py archive_expired`. Opening this page runs it.
    archive_expired()
    entity = (request.GET.get("entity") or "user").strip()
    if entity not in ("user", "course"):
        entity = "user"
    show = (request.GET.get("archived") or "only").strip()
    if show not in ("only", "include", "live"):
        show = "only"
    search_text = (request.GET.get("q") or "").strip()

    if entity == "course":
        queryset = Course.objects.select_related("lecture", "lecture__user").order_by("course_code")
        if search_text:
            queryset = queryset.filter(
                Q(course_code__icontains=search_text) | Q(course_name__icontains=search_text)
            )
        if show == "only":
            queryset = queryset.filter(is_archived=True)
        elif show == "live":
            queryset = queryset.filter(is_archived=False)
        page_obj, querystring = paginate(request, queryset, ARCHIVE_PAGE_SIZE)
        rows = [{"kind": "course", "course": course} for course in page_obj]
    else:
        queryset = User.objects.all().order_by("username")
        if search_text:
            queryset = queryset.filter(
                Q(username__icontains=search_text)
                | Q(first_name__icontains=search_text)
                | Q(last_name__icontains=search_text)
                | Q(email__icontains=search_text)
            )
        if show == "only":
            queryset = queryset.filter(is_archived=True)
        elif show == "live":
            queryset = queryset.filter(is_archived=False)
        page_obj, querystring = paginate(request, queryset, ARCHIVE_PAGE_SIZE)
        rows = [
            {
                "kind": "user",
                "user": user,
                "is_self": user.pk == request.user.pk,
                "is_last_admin": _is_last_active_admin(user),
            }
            for user in page_obj
        ]

    return render(
        request,
        "admin/archive.html",
        {
            "entity": entity,
            "show": show,
            "search_text": search_text,
            "rows": rows,
            "page_obj": page_obj,
            "querystring": querystring,
        },
    )


@login_required
@admin_required
@require_POST
def admin_archive_user(request, user_id):
    user = get_object_or_404(User, username=user_id)
    archive = request.POST.get("archive") == "1"
    if archive and user.pk == request.user.pk:
        messages.error(request, "You cannot archive your own account.")
        return redirect("admin_archive")
    if archive and _is_last_active_admin(user):
        messages.error(request, "The last active admin cannot be archived.")
        return redirect("admin_archive")
    _set_archived(user, archive)
    log_action(
        request,
        AuditLog.ACTION_USER_EDIT,
        target=user,
        details="Archived account." if archive else "Restored archived account.",
    )
    messages.success(
        request,
        f"{'Archived' if archive else 'Restored'} {user.username}. The record was not deleted.",
    )
    return redirect("admin_archive")


@login_required
@admin_required
@require_POST
def admin_archive_course(request, course_id):
    course = get_object_or_404(Course, pk=course_id)
    archive = request.POST.get("archive") == "1"
    _set_archived(course, archive)
    log_action(
        request,
        AuditLog.ACTION_COURSE_EDIT,
        target=course,
        details=f"{'Archived' if archive else 'Restored'} course {course.course_code}.",
    )
    messages.success(
        request,
        f"{'Archived' if archive else 'Restored'} {course.course_code}. The record was not deleted.",
    )
    return redirect("admin_archive")
