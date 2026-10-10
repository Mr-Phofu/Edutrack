"""System-wide search with filters for admins, and course-scoped search for lecturers."""

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from ..decorators import admin_or_lecturer_required, student_required
from ..forms import SearchForm
from ..models import Student, User
from ..search import (
    ENTITY_COURSE,
    ENTITY_LECTURER,
    ENTITY_STUDENT,
    course_result_rows,
    lecturer_result_rows,
    search_courses,
    search_lecturers,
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
    """A student searches their own courses, marks and attendance. Nobody else's."""
    student = get_object_or_404(Student.objects.select_related("user"), user=request.user)
    query = (request.GET.get("q") or "").strip()
    courses = []
    marks = []
    attendance = []
    if query:
        courses = list(
            student.enrollment.filter(
                Q(course__course_code__icontains=query) | Q(course__course_name__icontains=query)
            ).select_related("course")
        )
        marks = list(
            student.assessment_marks.filter(
                Q(assessment__name__icontains=query)
                | Q(assessment__course__course_code__icontains=query)
                | Q(assessment__course__course_name__icontains=query)
            ).select_related("assessment", "assessment__course")
        )
        attendance = list(
            student.attendance.filter(
                Q(course__course_code__icontains=query) | Q(course__course_name__icontains=query)
            ).select_related("course")
        )
        status_words = {"present": "P", "late": "L", "absent": "A", "excused": "E"}
        status = status_words.get(query.lower())
        if status:
            seen = {row.pk for row in attendance}
            extra = student.attendance.filter(status=status).select_related("course")
            attendance.extend(row for row in extra if row.pk not in seen)
    return render(
        request,
        "search/student_search.html",
        {
            "query": query,
            "courses": courses,
            "marks": marks,
            "attendance": attendance,
            "searched": bool(query),
        },
    )
