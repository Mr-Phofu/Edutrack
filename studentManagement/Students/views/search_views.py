"""System-wide search with filters for admins, and course-scoped search for lecturers."""

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.http import require_GET

from ..decorators import admin_or_lecturer_required, student_required
from ..forms import SearchForm, StudentSearchForm
from ..models import Course, User
from ..search import (
    ENTITY_COURSE,
    ENTITY_LECTURER,
    ENTITY_STUDENT,
    course_result_rows,
    directory_rows,
    lecturer_result_rows,
    search_courses,
    search_lecturers,
    search_student_directory,
    search_students,
    student_result_rows,
    visible_courses,
)
from ..viewhelpers import paginate

SEARCH_PAGE_SIZE = 20


@login_required
@admin_or_lecturer_required
@require_GET
def admin_search(request):
    courses = visible_courses(request.user)
    form = SearchForm(request.GET or None, courses=courses)
    entity = ENTITY_STUDENT
    filters = {}
    rows = []
    page_obj = None
    querystring = ""

    if form.is_valid() or not form.is_bound:
        if form.is_valid():
            filters = form.cleaned_data
            entity = filters.get("entity") or ENTITY_STUDENT
        else:
            entity = ENTITY_STUDENT

        if entity == ENTITY_LECTURER:
            queryset = search_lecturers(filters, request.user)
            page_obj, querystring = paginate(request, queryset, SEARCH_PAGE_SIZE)
            rows = lecturer_result_rows(page_obj)
        elif entity == ENTITY_COURSE:
            queryset = search_courses(filters, request.user)
            page_obj, querystring = paginate(request, queryset, SEARCH_PAGE_SIZE)
            rows = course_result_rows(page_obj)
        else:
            queryset = search_students(filters, request.user)
            page_obj, querystring = paginate(request, queryset, SEARCH_PAGE_SIZE)
            rows = student_result_rows(page_obj, course=filters.get("course"))

    return render(
        request,
        "search/system_search.html",
        {
            "form": form,
            "rows": rows,
            "entity": entity,
            "page_obj": page_obj,
            "querystring": querystring,
            "is_admin": request.user.role == User.ROLE_ADMIN,
            "search_url_name": request.resolver_match.url_name,
        },
    )


@login_required
@student_required
@require_GET
def student_search(request):
    """Students look up other students. No audit log and no admin actions."""
    courses = Course.objects.filter(is_archived=False).order_by("course_code")
    form = StudentSearchForm(request.GET or None, courses=courses)
    rows = []
    page_obj = None
    querystring = ""
    if form.is_valid() or not form.is_bound:
        filters = form.cleaned_data if form.is_valid() else {}
        queryset = search_student_directory(filters)
        page_obj, querystring = paginate(request, queryset, SEARCH_PAGE_SIZE)
        rows = directory_rows(page_obj)
    return render(
        request,
        "search/student_search.html",
        {
            "form": form,
            "rows": rows,
            "page_obj": page_obj,
            "querystring": querystring,
        },
    )
