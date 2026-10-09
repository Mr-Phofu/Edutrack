"""Admin CSV exports for users, enrolments, attendance and marks."""

import csv

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from ..decorators import admin_required
from ..models import AssessmentMark, Attendance, Course, Enrollment, User
from ..viewhelpers import csv_safe

DATASETS = {
    "users": "Users",
    "enrolments": "Enrolments",
    "attendance": "Attendance",
    "marks": "Marks",
}


def _csv_response(filename):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _selected_course(request):
    code = (request.GET.get("course") or "").strip()
    if not code:
        return None
    return Course.objects.filter(pk=code).first()


def _export_users():
    response = _csv_response("users.csv")
    writer = csv.writer(response)
    writer.writerow(["User ID", "First name", "Last name", "Role", "E-mail", "Active"])
    for user in User.objects.all().order_by("username"):
        writer.writerow(
            [
                user.username,
                csv_safe(user.first_name),
                csv_safe(user.last_name),
                user.role,
                csv_safe(user.email),
                "yes" if user.is_active else "no",
            ]
        )
    return response


def _export_enrolments(course):
    rows = Enrollment.objects.select_related("student", "student__user", "course").order_by(
        "course__course_code", "student__student_number"
    )
    if course is not None:
        rows = rows.filter(course=course)
    response = _csv_response("enrolments.csv")
    writer = csv.writer(response)
    writer.writerow(["Student ID", "Student name", "Course code", "Course name", "Enrolment date"])
    for row in rows:
        writer.writerow(
            [
                row.student.student_number,
                csv_safe(row.student.user.get_full_name() or row.student.user.username),
                row.course.course_code,
                csv_safe(row.course.course_name),
                row.enrollment_date,
            ]
        )
    return response


def _export_attendance(course):
    rows = Attendance.objects.select_related("student", "student__user", "course").order_by(
        "course__course_code", "class_date", "student__student_number"
    )
    if course is not None:
        rows = rows.filter(course=course)
    response = _csv_response("attendance.csv")
    writer = csv.writer(response)
    writer.writerow(["Student ID", "Student name", "Course code", "Class date", "Status"])
    for row in rows:
        writer.writerow(
            [
                row.student.student_number,
                csv_safe(row.student.user.get_full_name() or row.student.user.username),
                row.course.course_code,
                row.class_date,
                row.get_status_display(),
            ]
        )
    return response


def _export_marks(course):
    rows = AssessmentMark.objects.select_related(
        "student", "student__user", "assessment", "assessment__course"
    ).order_by("assessment__course__course_code", "student__student_number", "assessment__id")
    if course is not None:
        rows = rows.filter(assessment__course=course)
    response = _csv_response("marks.csv")
    writer = csv.writer(response)
    writer.writerow(["Student ID", "Student name", "Course code", "Assessment", "Percentage"])
    for row in rows:
        writer.writerow(
            [
                row.student.student_number,
                csv_safe(row.student.user.get_full_name() or row.student.user.username),
                row.assessment.course_id,
                csv_safe(row.assessment.name),
                row.percentage,
            ]
        )
    return response


EXPORTERS = {
    "users": lambda course: _export_users(),
    "enrolments": _export_enrolments,
    "attendance": _export_attendance,
    "marks": _export_marks,
}


@login_required
@admin_required
@require_GET
def admin_export_csv(request):
    dataset = (request.GET.get("dataset") or "").strip()
    if dataset in EXPORTERS:
        return EXPORTERS[dataset](_selected_course(request))

    return render(
        request,
        "reports/export_csv.html",
        {
            "datasets": DATASETS,
            "courses": Course.objects.order_by("course_code"),
            "selected_dataset": dataset,
            "selected_course": request.GET.get("course") or "",
        },
    )
