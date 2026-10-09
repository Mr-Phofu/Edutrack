import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from ..decorators import student_required
from ..models import Student
from ..utils import (
    ACHIEVEMENT_LEVEL_LEGEND,
    CONDUCT_AT_RISK,
    CONDUCT_GOOD_STANDING,
    REPORT_DISTINCTION_MIN,
    attendance_for_student,
    attendance_to_json,
    conduct_summary_for_student,
    course_mark_summary,
    course_summary_to_json,
    weighted_average,
    describe_mark,
    to_float,
)


def _current_student(request):
    # The signed-in student's own record. A student can never see anyone else's data.
    return get_object_or_404(Student.objects.select_related("user"), user=request.user)


def _course_summaries(student):
    # One mark summary for every course the student is enrolled in
    enrolled = student.enrollment.select_related("course").order_by("course__course_code")
    summaries = []
    for enrollment in enrolled:
        summary = course_mark_summary(student, enrollment.course)
        summary["attendance"] = attendance_for_student(student, course=enrollment.course)
        summaries.append(summary)
    return summaries


def _overall_average(summaries):
    # Credit-weighted average of the course final marks, using only courses that have a mark
    pairs = [(row["final_mark"], row["credits"] or 1) for row in summaries]
    return describe_mark(weighted_average(pairs))


def _performance_data(student, summaries):
    # Everything the charts need, ready to turn into JSON
    overall_mark = _overall_average(summaries)
    attendance = attendance_for_student(student)
    return {
        "student_number": student.student_number,
        "labels": [row["course_code"] for row in summaries],
        "final_marks": [to_float(row["final_mark"]) for row in summaries],
        "levels": [row["level"] for row in summaries],
        "courses": [course_summary_to_json(row) for row in summaries],
        "overall": {
            "average": to_float(overall_mark["percentage"]),
            "level": overall_mark["level"],
            "outcome": overall_mark["outcome"],
        },
        "attendance": attendance_to_json(attendance),
        "conduct": conduct_summary_for_student(student),
    }


@student_required
def student_dashboard(request):
    """
    # This section allows for: Showing a signed-in student their enrolled courses, percentage marks, weighted course averages, attendance and conduct status, plus the chart data. Only students can open it.
    """
    student = _current_student(request)
    summaries = _course_summaries(student)
    chart_data = _performance_data(student, summaries)

    context = {
        "student": student,
        "enrolled_courses": summaries,
        "overall": _overall_average(summaries),
        "attendance_stats": attendance_for_student(student),
        "conduct": chart_data["conduct"],
        # In the template use: {{ chart_data|json_script:"chart-data" }}
        "chart_data": chart_data,
    }
    return render(request, "analytics/dashboard.html", context)


@student_required
@require_GET
def student_performance_json(request):
    """
    # This section allows for: Giving a signed-in student their marks, attendance and conduct as JSON so the charts on the page can draw themselves. Only students can open it.
    """
    student = _current_student(request)
    return JsonResponse(_performance_data(student, _course_summaries(student)))


@student_required
def student_marks(request):
    """
    # This section allows for: Letting a signed-in student see every assessment mark in each of their courses, together with the weighted final mark, achievement level (1 to 7) and outcome. Only students can open it.
    """
    student = _current_student(request)
    summaries = _course_summaries(student)
    return render(
        request,
        "grades/performance.html",
        {
            "student": student,
            "courses": summaries,
            "overall": _overall_average(summaries),
            "chart_data": _performance_data(student, summaries),
        },
    )


@student_required
def student_attendance(request):
    """
    # This section allows for: Letting a signed-in student see their class-by-class attendance and their attendance percentage for each course, with a warning if they are below the 80% sub-minimum. Only students can open it.
    """
    student = _current_student(request)
    records = student.attendance.select_related("course").order_by("-class_date")

    per_course = []
    for enrollment in student.enrollment.select_related("course").order_by("course__course_code"):
        per_course.append(
            {
                "course": enrollment.course,
                "stats": attendance_for_student(student, course=enrollment.course),
            }
        )

    return render(
        request,
        "attendance/history.html",
        {
            "student": student,
            "attendance": records,
            "attendance_stats": attendance_for_student(student),
            "course_attendance": per_course,
        },
    )


def _json_for_script(value):
    # json.dumps text that is safe to print inside a <script> tag with |safe
    # (angle brackets and ampersands are escaped so "</script>" can never appear)
    return (
        json.dumps(value)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def _attendance_badge(stats):
    # Colour for an attendance percentage: green at 80% or more, red below it, grey with no data
    if stats["meets_minimum"] is None:
        return "badge-muted"
    return "status-grade" if stats["meets_minimum"] else "status-danger"


def _conduct_badge(status):
    if status == CONDUCT_GOOD_STANDING:
        return "status-grade"
    if status == CONDUCT_AT_RISK:
        return "status-danger"
    return "status-warning"


@student_required
def student_report(request):
    """
    # This section allows for: Showing a signed-in student a printable academic report with a bar chart of their course marks, South African achievement levels (1 to 7), distinction badges (80% and above), attendance percentages and conduct standing, plus an Export to PDF button. Only students can open it.
    """
    student = _current_student(request)
    summaries = _course_summaries(student)

    report_rows = []
    for row in summaries:
        mark = row["final_mark"]
        report_rows.append(
            {
                "course_code": row["course_code"],
                "course_name": row["course_name"],
                "credits": row["credits"],
                "final_mark": mark,
                "level": row["level"],
                "outcome": row["outcome"],
                "is_distinction": mark is not None and mark >= REPORT_DISTINCTION_MIN,
                "attendance": row["attendance"],
                "attendance_badge": _attendance_badge(row["attendance"]),
            }
        )

    overall = _overall_average(summaries)
    overall_mark = overall["percentage"]
    attendance = attendance_for_student(student)
    conduct = conduct_summary_for_student(student)

    context = {
        "student": student,
        "generated_on": timezone.localdate(),
        "report_rows": report_rows,
        # Chart.js data, already JSON text (use with |safe)
        "courses_json": _json_for_script([row["course_code"] for row in report_rows]),
        "scores_json": _json_for_script([to_float(row["final_mark"]) for row in report_rows]),
        "overall": overall,
        "overall_is_distinction": overall_mark is not None and overall_mark >= REPORT_DISTINCTION_MIN,
        "distinction_min": REPORT_DISTINCTION_MIN,
        "distinction_count": sum(1 for row in report_rows if row["is_distinction"]),
        "attendance_stats": attendance,
        "attendance_badge": _attendance_badge(attendance),
        "conduct": conduct,
        "conduct_badge": _conduct_badge(conduct["status"]),
        "level_legend": ACHIEVEMENT_LEVEL_LEGEND,
    }
    return render(request, "reports/student_report.html", context)
