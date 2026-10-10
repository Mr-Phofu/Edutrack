"""Admin institutional report."""

import json

from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET

from ..decorators import admin_required
from ..models import Course, Lecture
from ..reports import AT_RISK_ATTENDANCE, AT_RISK_MARK, institutional_report
from ..utils import ACHIEVEMENT_LEVEL_LEGEND, DISTINCTION_MIN


def _report_date(raw):
    raw = (raw or "").strip()
    if not raw:
        return None, False
    try:
        parsed = parse_date(raw)
    except ValueError:
        parsed = None
    return parsed, parsed is None


def _json_for_script(value):
    return (
        json.dumps(value)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


@login_required
@admin_required
@require_GET
def admin_reports(request):
    department = (request.GET.get("department") or "").strip()
    if department not in dict(Lecture.DEPARTMENTS):
        department = ""
    course_code = (request.GET.get("course") or "").strip()
    course = Course.objects.filter(pk=course_code).first() if course_code else None
    date_from, from_bad = _report_date(request.GET.get("date_from"))
    date_to, to_bad = _report_date(request.GET.get("date_to"))
    date_error = ""
    if from_bad or to_bad:
        date_error = "Enter From and To as real dates."
        date_from = None
        date_to = None
    elif date_from and date_to and date_from > date_to:
        date_error = "The end date cannot be before the start date."
        date_from = None
        date_to = None

    report = institutional_report(department=department, course=course, date_from=date_from, date_to=date_to)
    return render(
        request,
        "reports/institutional.html",
        {
            "report": report,
            "rows": report["rows"],
            "at_risk": report["at_risk"],
            "department": department,
            "selected_course": course,
            "date_from": date_from,
            "date_to": date_to,
            "date_error": date_error,
            "departments": Lecture.DEPARTMENTS,
            "courses": Course.objects.order_by("course_code"),
            "generated_on": timezone.localdate(),
            "distinction_min": DISTINCTION_MIN,
            "at_risk_mark": AT_RISK_MARK,
            "at_risk_attendance": AT_RISK_ATTENDANCE,
            "level_legend": ACHIEVEMENT_LEVEL_LEGEND,
            "chart_labels_json": _json_for_script(report["chart_labels"]),
            "chart_averages_json": _json_for_script(report["chart_averages"]),
            "chart_pass_json": _json_for_script(report["chart_pass_rates"]),
            "chart_level_labels_json": _json_for_script(report["chart_level_labels"]),
            "chart_levels_json": _json_for_script(report["chart_levels"]),
        },
    )
