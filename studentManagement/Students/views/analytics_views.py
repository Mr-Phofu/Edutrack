"""Lecturer course analytics."""

from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from ..decorators import lecturer_required
from ..models import Attendance, Course, Lecture
from ..reports import AT_RISK_ATTENDANCE, AT_RISK_MARK, course_report_row
from ..utils import to_float


def _current_lecturer(request):
    return get_object_or_404(Lecture.objects.select_related("user"), user=request.user)


def _attendance_trend(course):
    rows = (
        Attendance.objects.filter(course=course)
        .values("class_date", "status")
        .annotate(total=Count("id"))
        .order_by("class_date")
    )
    by_date = {}
    for row in rows:
        day = row["class_date"].isoformat()
        bucket = by_date.setdefault(day, {"P": 0, "L": 0, "A": 0, "E": 0})
        bucket[row["status"]] = row["total"]
    labels = list(by_date.keys())
    return {
        "labels": labels,
        "present": [by_date[day]["P"] for day in labels],
        "late": [by_date[day]["L"] for day in labels],
        "absent": [by_date[day]["A"] for day in labels],
    }


@login_required
@lecturer_required
@require_GET
def lecturer_analytics(request):
    lecturer = _current_lecturer(request)
    courses = Course.objects.filter(lecture=lecturer, is_archived=False).order_by("course_code")
    selected_code = (request.GET.get("course") or "").strip()
    selected = courses.filter(pk=selected_code).first() if selected_code else courses.first()
    report = course_report_row(selected) if selected else None
    trend = _attendance_trend(selected) if selected else {"labels": [], "present": [], "late": [], "absent": []}
    chart = {}
    if report:
        chart = {
            "levels": [report["levels"].get(level, 0) for level in range(1, 8)],
            "level_labels": [f"Level {level}" for level in range(1, 8)],
            "trend": trend,
            "average": to_float(report["average"]),
        }
    return render(
        request,
        "analytics/lecturer.html",
        {
            "lecturer": lecturer,
            "courses": courses,
            "selected_course": selected,
            "report": report,
            "chart": chart,
            "at_risk_mark": AT_RISK_MARK,
            "at_risk_attendance": AT_RISK_ATTENDANCE,
        },
    )
