import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from ..audit import log_action
from ..decorators import student_required
from ..forms import StudentProfileForm
from ..models import AssessmentMark, Attendance, AuditLog, Course, Enrollment, Student
from ..utils import (
    PASS_MIN,
    overall_standing,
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
    student = _current_student(request)
    return JsonResponse(_performance_data(student, _course_summaries(student)))


@student_required
def student_marks(request):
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


@login_required
@student_required
def academic_transcript(request):
    student = _current_student(request)
    summaries = _course_summaries(student)

    overall = _overall_average(summaries)
    average = overall["percentage"]

    credits_completed = sum(row["credits"] for row in summaries if row["passed"])
    credits_registered = sum(row["credits"] for row in summaries)

    context = {
        "student": student,
        "generated_on": timezone.localdate(),
        "courses": summaries,
        "overall": overall,
        "average": average,
        "credits_completed": credits_completed,
        "credits_registered": credits_registered,
        "standing": overall_standing(average),
        "pass_mark": PASS_MIN,
    }
    return render(request, "reports/academic_transcript.html", context)


@login_required
@student_required
@require_http_methods(["GET", "POST"])
def student_profile(request):
    student = _current_student(request)
    form = StudentProfileForm(
        request.POST or None,
        initial={"email": student.user.email, "phone_number": student.phone_number},
    )
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        student.user.email = data["email"] or f"{student.student_number}@edutrack.ac.za"
        student.user.save(update_fields=["email"])
        student.phone_number = data.get("phone_number") or ""
        student.save()
        log_action(
            request,
            AuditLog.ACTION_USER_EDIT,
            target=student.user,
            details=f"Updated own profile ({student.student_number}).",
        )
        messages.success(request, "Your profile has been saved.")
        return redirect("student_profile")
    return render(request, "students/profile.html", {"student": student, "form": form})


ACTION_ENROLL = "enroll"
ACTION_DROP = "drop"


def _enroll(request, student, course_code):
    # Add the student to a course, unless it is full or they are already in it
    with transaction.atomic():
        course = Course.objects.select_for_update().filter(pk=course_code).first()
        if course is None:
            messages.error(request, "That course does not exist.")
        elif course.is_archived:
            messages.error(request, f"{course.course_code} has been archived and cannot be joined.")
        elif Enrollment.objects.filter(student=student, course=course).exists():
            messages.warning(request, f"You are already enrolled in {course.course_code}.")
        elif Enrollment.objects.filter(course=course).count() >= course.max_capacity:
            messages.error(request, f"{course.course_code} is full ({course.max_capacity} students).")
        else:
            Enrollment.objects.create(student=student, course=course)
            log_action(
                request,
                AuditLog.ACTION_ENROLMENT_ADD,
                target=student,
                details=f"Enrolled {student.student_number} in {course.course_code}.",
            )
            messages.success(request, f"You are now enrolled in {course.course_code}.")


def _drop(request, student, course_code):
    # Remove the student from a course, unless marks have already been recorded for them in it
    with transaction.atomic():
        enrollment = Enrollment.objects.filter(student=student, course_id=course_code).select_related("course").first()
        if enrollment is None:
            messages.error(request, "You are not enrolled in that course.")
        elif AssessmentMark.objects.filter(student=student, assessment__course_id=course_code).exists():
            # Dropping would leave marks behind with no enrolment, so the student must ask an admin
            messages.error(
                request,
                f"Marks have already been recorded for you in {course_code}, so it cannot be dropped here. "
                "Please contact an administrator.",
            )
        else:
            # Their attendance for the course goes with the enrolment
            Attendance.objects.filter(student=student, course_id=course_code).delete()
            enrollment.delete()
            log_action(
                request,
                AuditLog.ACTION_ENROLMENT_REMOVE,
                target=student,
                details=f"Dropped {course_code}.",
            )
            messages.success(request, f"You have dropped {course_code}.")


@login_required
@student_required
@require_http_methods(["GET", "POST"])
def module_registration(request):
    student = _current_student(request)

    if request.method == "POST":
        action = request.POST.get("action")
        course_code = (request.POST.get("course_code") or "").strip()
        if action == ACTION_ENROLL:
            _enroll(request, student, course_code)
        elif action == ACTION_DROP:
            _drop(request, student, course_code)
        else:
            messages.error(request, "Choose Enroll or Drop.")
        # Redirect so a page refresh cannot send the same action twice
        return redirect("student_module_registration")

    enrolled_codes = set(student.enrollment.values_list("course_id", flat=True))
    courses = (
        Course.objects.select_related("lecture", "lecture__user")
        .annotate(enrolled_count=Count("courses_registerd"))
        .filter(Q(is_archived=False) | Q(course_code__in=enrolled_codes))
        .order_by("course_code")
    )
    rows = []
    for course in courses:
        is_enrolled = course.course_code in enrolled_codes
        rows.append(
            {
                "course": course,
                "enrolled_count": course.enrolled_count,
                "seats_left": max(course.max_capacity - course.enrolled_count, 0),
                "is_enrolled": is_enrolled,
                "is_full": course.enrolled_count >= course.max_capacity,
            }
        )
    my_credits = sum(row["course"].credits for row in rows if row["is_enrolled"])
    return render(
        request,
        "courses/module_registration.html",
        {"student": student, "rows": rows, "my_credits": my_credits},
    )
