"""Disciplinary history list and admin CSV export."""

import csv

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from ..decorators import admin_required, student_required
from ..forms import ConductFilterForm
from ..models import DisciplinaryHistory, Student
from ..utils import conduct_summary_for_student
from ..viewhelpers import csv_safe, paginate

CONDUCT_PAGE_SIZE = 20


def _filtered_history(cleaned):
    records = DisciplinaryHistory.objects.select_related("student", "student__user", "logged_by", "logged_by__user")
    student_number = cleaned.get("student_number") or ""
    date_from = cleaned.get("date_from")
    date_to = cleaned.get("date_to")
    if student_number:
        records = records.filter(student__student_number__icontains=student_number)
    if date_from:
        records = records.filter(incident_date__gte=date_from)
    if date_to:
        records = records.filter(incident_date__lte=date_to)
    return records.order_by("-incident_date", "-id")


def _write_conduct_csv(records):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="disciplinary-history.csv"'
    writer = csv.writer(response)
    writer.writerow(["Date", "Student ID", "Student name", "Points", "Description", "Action taken", "Logged by"])
    for row in records:
        logged_by = ""
        if row.logged_by_id:
            logged_by = row.logged_by.user.get_full_name() or row.logged_by.employee_id
        writer.writerow(
            [
                row.incident_date,
                row.student.student_number,
                csv_safe(row.student.user.get_full_name() or row.student.user.username),
                row.points,
                csv_safe(row.description),
                csv_safe(row.action_taken),
                csv_safe(logged_by),
            ]
        )
    return response


@login_required
@admin_required
@require_GET
def admin_conduct_history(request):
    form = ConductFilterForm(request.GET or None)
    records = DisciplinaryHistory.objects.none()
    if form.is_valid() or not form.is_bound:
        records = _filtered_history(form.cleaned_data if form.is_valid() else {})
    page_obj, querystring = paginate(request, records, CONDUCT_PAGE_SIZE)
    return render(
        request,
        "disciplinary/history.html",
        {
            "form": form,
            "rows": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
            "is_admin": True,
        },
    )


@login_required
@admin_required
@require_GET
def admin_conduct_export(request):
    form = ConductFilterForm(request.GET or None)
    if form.is_valid() or not form.is_bound:
        records = _filtered_history(form.cleaned_data if form.is_valid() else {})
    else:
        records = DisciplinaryHistory.objects.none()
    return _write_conduct_csv(records)


@login_required
@student_required
@require_GET
def student_conduct_record(request):
    student = get_object_or_404(Student.objects.select_related("user"), user=request.user)
    records = student.disciplinary_records.select_related("logged_by", "logged_by__user").order_by(
        "-incident_date", "-id"
    )
    page_obj, querystring = paginate(request, records, CONDUCT_PAGE_SIZE)
    return render(
        request,
        "disciplinary/history.html",
        {
            "form": None,
            "rows": page_obj,
            "page_obj": page_obj,
            "querystring": querystring,
            "is_admin": False,
            "student": student,
            "conduct": conduct_summary_for_student(student),
        },
    )
