"""Institutional report calculations (FR12)."""

from decimal import Decimal

from .models import Course
from .utils import (
    ACHIEVEMENT_LEVEL_BANDS,
    PASS_MIN,
    attendance_for_student,
    course_mark_summary,
    to_float,
)

AT_RISK_MARK = PASS_MIN
AT_RISK_ATTENDANCE = Decimal("75")


def _mean(values):
    if not values:
        return None
    total = sum(values, Decimal("0"))
    return (total / Decimal(len(values))).quantize(Decimal("0.01"))


def course_report_row(course, date_from=None, date_to=None):
    """
    One course: average final mark, pass rate, distinction count, attendance
    average, SA level counts, and at-risk students (<50% mark or <75% attendance).
    """
    enrollments = course.courses_registerd.select_related("student", "student__user")
    # Enrolment count uses enrollment_date. Marks and attendance use their own dates,
    # so a student enrolled earlier can still appear for a mark inside the range.
    enrolment_rows = enrollments
    if date_from:
        enrolment_rows = enrolment_rows.filter(enrollment_date__gte=date_from)
    if date_to:
        enrolment_rows = enrolment_rows.filter(enrollment_date__lte=date_to)
    enrolled = enrolment_rows.count()
    marks = []
    attendance_values = []
    passed = 0
    distinctions = 0
    levels = {level: 0 for _, level in ACHIEVEMENT_LEVEL_BANDS}
    at_risk = []

    for enrollment in enrollments:
        student = enrollment.student
        summary = course_mark_summary(student, course, date_from=date_from, date_to=date_to)
        attend = attendance_for_student(student, course=course, date_from=date_from, date_to=date_to)
        final_mark = summary["final_mark"]
        if final_mark is not None:
            marks.append(final_mark)
            if summary["passed"]:
                passed += 1
            if summary["is_distinction"]:
                distinctions += 1
            if summary["level"]:
                levels[summary["level"]] = levels.get(summary["level"], 0) + 1

        if attend["percentage"] is not None:
            attendance_values.append(attend["percentage"])

        mark_risk = final_mark is not None and final_mark < AT_RISK_MARK
        attend_risk = attend["percentage"] is not None and attend["percentage"] < AT_RISK_ATTENDANCE
        if mark_risk or attend_risk:
            reasons = []
            if mark_risk:
                reasons.append(f"mark {final_mark}%")
            if attend_risk:
                reasons.append(f"attendance {attend['percentage']}%")
            at_risk.append(
                {
                    "student": student,
                    "student_number": student.student_number,
                    "name": student.user.get_full_name() or student.user.username,
                    "final_mark": final_mark,
                    "attendance": attend["percentage"],
                    "reasons": reasons,
                }
            )

    marked = len(marks)
    average = _mean(marks)
    pass_rate = None
    if marked:
        pass_rate = (Decimal(passed) * Decimal("100") / Decimal(marked)).quantize(Decimal("0.01"))

    return {
        "course": course,
        "course_code": course.course_code,
        "course_name": course.course_name,
        "enrolled": enrolled,
        "average": average,
        "pass_rate": pass_rate,
        "distinctions": distinctions,
        "attendance_average": _mean(attendance_values),
        "levels": levels,
        "at_risk": at_risk,
        "marked": marked,
    }


def institutional_report(department="", course=None, date_from=None, date_to=None):
    courses = Course.objects.filter(is_archived=False).select_related("lecture", "lecture__user").order_by("course_code")
    if department:
        courses = courses.filter(lecture__department=department)
    if course is not None:
        courses = courses.filter(pk=course.pk)

    rows = [course_report_row(item, date_from=date_from, date_to=date_to) for item in courses]
    all_at_risk = []
    level_totals = {level: 0 for _, level in ACHIEVEMENT_LEVEL_BANDS}
    for row in rows:
        all_at_risk.extend({"course_code": row["course_code"], **item} for item in row["at_risk"])
        for level, count in row["levels"].items():
            level_totals[level] = level_totals.get(level, 0) + count

    averages = [row["average"] for row in rows if row["average"] is not None]
    pass_rates = [row["pass_rate"] for row in rows if row["pass_rate"] is not None]
    attendances = [row["attendance_average"] for row in rows if row["attendance_average"] is not None]
    return {
        "rows": rows,
        "at_risk": all_at_risk,
        "level_totals": level_totals,
        "enrolled_total": sum(row["enrolled"] for row in rows),
        "distinction_total": sum(row["distinctions"] for row in rows),
        "overall_average": _mean(averages),
        "overall_pass_rate": _mean(pass_rates),
        "overall_attendance": _mean(attendances),
        "chart_labels": [row["course_code"] for row in rows],
        "chart_averages": [to_float(row["average"]) for row in rows],
        "chart_pass_rates": [to_float(row["pass_rate"]) for row in rows],
        "chart_levels": [level_totals.get(level, 0) for _, level in sorted(ACHIEVEMENT_LEVEL_BANDS, key=lambda pair: pair[1], reverse=True)],
        "chart_level_labels": [f"Level {level}" for _, level in sorted(ACHIEVEMENT_LEVEL_BANDS, key=lambda pair: pair[1], reverse=True)],
    }
