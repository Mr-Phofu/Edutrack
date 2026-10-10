import csv
import re
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from ..audit import describe_mark_change, log_action
from ..decorators import lecturer_required
from ..forms import AssessmentForm, AttendanceRegisterForm, BulkMarkEntryForm, ConductLogForm, MarkEntryForm
from ..models import Assessment, AssessmentMark, Attendance, AuditLog, Course, DisciplinaryHistory, Enrollment, Lecture
from ..viewhelpers import csv_safe, paginate
from ..utils import (
    attendance_for_student,
    conduct_summary_for_student,
    course_mark_summary,
    weighted_average,
)


def _current_lecturer(request):
    # The signed-in lecturer's own record
    return get_object_or_404(Lecture.objects.select_related("user"), user=request.user)


def _my_courses(lecturer):
    # Only the courses this lecturer has been assigned to
    return Course.objects.filter(lecture=lecturer, is_archived=False).order_by("course_code")


def _owned_course(lecturer, course_id):
    """
    Return the course only when this lecturer teaches it.
    A course that does not exist is a 404. A course that belongs to someone else is a 403.
    (Admins are not allowed here, the same as every other lecturer page.)
    """
    course = get_object_or_404(Course, pk=course_id)
    if course.lecture_id != lecturer.pk:
        raise PermissionDenied("You can only work with courses that are assigned to you.")
    return course


def _enrolled_students(course):
    # Everyone enrolled in the course, in student number order
    enrollments = course.courses_registerd.select_related("student", "student__user").order_by(
        "student__student_number"
    )
    return [enrollment.student for enrollment in enrollments]


@lecturer_required
def roster_view(request):
    lecturer = _current_lecturer(request)
    courses = _my_courses(lecturer)

    # Narrow down to one course when the lecturer picks one
    selected_course = None
    selected_code = (request.GET.get("course") or "").strip()
    if selected_code:
        selected_course = courses.filter(course_code=selected_code).first()
        if selected_course is None:
            messages.error(request, "You can only view courses that are assigned to you.")

    enrollments = (
        Enrollment.objects.filter(course__in=[selected_course] if selected_course else courses)
        .select_related("student", "student__user", "course")
        .order_by("course__course_code", "student__student_number")
    )

    search_text = (request.GET.get("q") or "").strip()
    if search_text:
        enrollments = enrollments.filter(
            Q(student__student_number__icontains=search_text)
            | Q(student__user__first_name__icontains=search_text)
            | Q(student__user__last_name__icontains=search_text)
        )

    roster = []
    for enrollment in enrollments:
        student = enrollment.student
        roster.append(
            {
                "student": student,
                "course": enrollment.course,
                "marks": course_mark_summary(student, enrollment.course, published_only=False),
                "attendance": attendance_for_student(student, course=enrollment.course),
                "conduct": conduct_summary_for_student(student),
            }
        )

    return render(
        request,
        "teachers/list.html",
        {
            "lecturer": lecturer,
            "courses": courses,
            "selected_course": selected_course,
            "search_text": search_text,
            "roster": roster,
        },
    )


@lecturer_required
@require_http_methods(["GET", "POST"])
def assessment_create_view(request):
    lecturer = _current_lecturer(request)
    form = AssessmentForm(request.POST or None, lecturer=lecturer)

    if request.method == "POST" and form.is_valid():
        assessment = form.save()
        messages.success(
            request,
            f"Added {assessment.name} ({assessment.weight}%) to {assessment.course.course_code}.",
        )
        return redirect("lecturer_mark_entry")

    return render(
        request,
        "grades/entry_grid.html",
        {
            "lecturer": lecturer,
            "courses": _my_courses(lecturer),
            "assessment_form": form,
            "mark_form": MarkEntryForm(lecturer=lecturer),
        },
    )


@lecturer_required
@require_http_methods(["GET", "POST"])
def mark_entry_view(request):
    lecturer = _current_lecturer(request)
    courses = _my_courses(lecturer)
    form = MarkEntryForm(request.POST or None, lecturer=lecturer)

    if request.method == "POST" and form.is_valid():
        student = form.cleaned_data["student"]
        assessment = form.cleaned_data["assessment"]
        score = form.cleaned_data["score"]

        existing = AssessmentMark.objects.filter(student=student, assessment=assessment).first()
        old_value = existing.score if existing else None
        with transaction.atomic():
            AssessmentMark.objects.update_or_create(
                student=student,
                assessment=assessment,
                defaults={"score": score, "recorded_by": lecturer},
            )
        log_action(
            request,
            AuditLog.ACTION_MARK_CREATE if old_value is None else AuditLog.ACTION_MARK_UPDATE,
            target=student,
            details=f"{assessment.course_id} {assessment.name}: {describe_mark_change(old_value, score)}",
        )

        # Show the student's updated final mark straight away
        summary = course_mark_summary(student, assessment.course, published_only=False)
        messages.success(
            request,
            f"Saved {score}% for {student.student_number} in {assessment.name}. "
            f"Final mark so far: {summary['final_mark']}% "
            f"(Level {summary['level']}, {summary['outcome']}).",
        )
        return redirect("lecturer_mark_entry")

    confirm_assessment = None
    raw_confirm = (request.GET.get("confirm_delete") or "").strip()
    if raw_confirm.isdigit():
        confirm_assessment = Assessment.objects.filter(
            pk=int(raw_confirm), course__lecture=lecturer
        ).select_related("course").first()

    return render(
        request,
        "grades/entry_grid.html",
        {
            "lecturer": lecturer,
            "courses": courses,
            "mark_form": form,
            "assessment_form": AssessmentForm(lecturer=lecturer),
            "confirm_assessment": confirm_assessment,
        },
    )


@lecturer_required
@require_POST
def lecturer_delete_assessment(request, assessment_id):
    lecturer = _current_lecturer(request)
    assessment = get_object_or_404(Assessment.objects.select_related("course"), pk=assessment_id)
    _owned_course(lecturer, assessment.course_id)

    mark_count = assessment.marks.count()
    if mark_count and request.POST.get("confirm") != "yes":
        messages.warning(
            request,
            f"{assessment.name} in {assessment.course.course_code} has {mark_count} mark(s). "
            "Deleting it will remove all of them. Confirm to delete.",
        )
        return redirect(
            f"{reverse('lecturer_mark_entry')}?{urlencode({'confirm_delete': assessment.pk})}"
        )

    label = str(assessment)
    with transaction.atomic():
        assessment.delete()
    log_action(
        request,
        AuditLog.ACTION_ASSESSMENT_DELETE,
        target_type="Assessment",
        target_id=str(assessment_id),
        details=f"Deleted {label} and {mark_count} mark(s).",
    )
    if mark_count:
        messages.success(request, f"Deleted {label} with {mark_count} mark(s).")
    else:
        messages.success(request, f"Deleted {label}.")
    return redirect("lecturer_mark_entry")


@lecturer_required
@require_http_methods(["GET", "POST"])
def conduct_log_view(request):
    lecturer = _current_lecturer(request)
    form = ConductLogForm(request.POST or None, lecturer=lecturer)

    if request.method == "POST" and form.is_valid():
        student = form.cleaned_data["student"]
        with transaction.atomic():
            entry = DisciplinaryHistory.objects.create(
                student=student,
                description=form.cleaned_data["description"],
                action_taken=form.cleaned_data["action_taken"],
                points=form.cleaned_data["points"],
                logged_by=lecturer,
            )
            log_action(
                request,
                AuditLog.ACTION_CONDUCT_LOG,
                target=entry,
                details=f"Logged {entry.points:+d} points for {student.student_number}.",
            )
        conduct = conduct_summary_for_student(student)
        messages.success(
            request,
            f"Logged {form.cleaned_data['points']:+d} points for {student.student_number}. "
            f"Conduct score is now {conduct['score']} ({conduct['status']}).",
        )
        return redirect("lecturer_conduct")

    # Show the students this lecturer is allowed to log conduct for
    roster = (
        Enrollment.objects.filter(course__lecture=lecturer)
        .select_related("student", "student__user", "course")
        .order_by("student__student_number")
    )
    return render(
        request,
        "disciplinary/incident_form.html",
        {"lecturer": lecturer, "conduct_form": form, "roster": roster},
    )


@login_required
@lecturer_required
@require_http_methods(["GET", "POST"])
def bulk_mark_entry(request, course_id, assessment_id):
    lecturer = _current_lecturer(request)
    course = _owned_course(lecturer, course_id)
    assessment = get_object_or_404(Assessment, pk=assessment_id, course=course)

    students = _enrolled_students(course)
    existing = {
        mark.student_id: mark.score for mark in AssessmentMark.objects.filter(assessment=assessment)
    }
    form = BulkMarkEntryForm(request.POST or None, students=students, existing=existing)

    if request.method == "POST":
        if form.is_valid():
            created = updated = 0
            # All the rows are saved together, or none of them are
            with transaction.atomic():
                for student_number, score in form.entered_marks().items():
                    old_value = existing.get(student_number)
                    _, was_created = AssessmentMark.objects.update_or_create(
                        student_id=student_number,
                        assessment=assessment,
                        defaults={"score": score, "recorded_by": lecturer},
                    )
                    if was_created:
                        created += 1
                    else:
                        updated += 1
                    if was_created or old_value != score:
                        log_action(
                            request,
                            AuditLog.ACTION_MARK_CREATE if was_created else AuditLog.ACTION_MARK_UPDATE,
                            target_type="Student",
                            target_id=student_number,
                            details=(
                                f"{course.course_code} {assessment.name}: "
                                f"{describe_mark_change(old_value, score)}"
                            ),
                        )
            messages.success(
                request,
                f"Saved marks for {assessment.name}: {created} added, {updated} updated.",
            )
            return redirect("lecturer_bulk_mark_entry", course_id=course.course_code, assessment_id=assessment.pk)
        messages.error(request, "Some marks are not valid, so nothing was saved. Fix the rows marked in red.")

    rows = [
        {
            "student": student,
            "field": form[form.field_name(student)],
            "saved_mark": existing.get(student.student_number),
        }
        for student in students
    ]
    return render(
        request,
        "grades/bulk_mark_entry.html",
        {
            "lecturer": lecturer,
            "course": course,
            "assessment": assessment,
            "assessments": course.assessments.order_by("id"),
            "form": form,
            "rows": rows,
        },
    )


def _safe_parse_date(raw):
    # parse_date raises ValueError for text that looks like a date but is not one (like 2026-13-45)
    try:
        return parse_date((raw or "").strip())
    except ValueError:
        return None


def _attendance_date_from_request(request):
    """Read ?date=YYYY-MM-DD. A missing, bad or future date falls back to today."""
    today = timezone.localdate()
    raw = (request.GET.get("date") or "").strip()
    if not raw:
        return today, None
    chosen = _safe_parse_date(raw)
    if chosen is None:
        return today, "That date is not valid, so today's date is shown."
    if chosen > today:
        return today, "Attendance cannot be taken for a future date, so today's date is shown."
    return chosen, None


@login_required
@lecturer_required
@require_http_methods(["GET", "POST"])
def mark_attendance(request, course_id):
    lecturer = _current_lecturer(request)
    course = _owned_course(lecturer, course_id)
    students = _enrolled_students(course)

    if request.method == "POST":
        # The date comes from the form being saved
        form = AttendanceRegisterForm(request.POST, students=students)
        if form.is_valid():
            class_date = form.cleaned_data["class_date"]
            with transaction.atomic():
                for student_number, status in form.statuses().items():
                    Attendance.objects.update_or_create(
                        student_id=student_number,
                        course=course,
                        class_date=class_date,
                        defaults={"status": status},
                    )
                log_action(
                    request,
                    AuditLog.ACTION_ATTENDANCE_SAVE,
                    target=course,
                    details=f"Saved attendance for {course.course_code} on {class_date:%Y-%m-%d}.",
                )
            messages.success(request, f"Attendance saved for {course.course_code} on {class_date:%d %b %Y}.")
            query = urlencode({"date": class_date.isoformat()})
            return redirect(f"{reverse('lecturer_mark_attendance', args=[course.course_code])}?{query}")
        messages.error(request, "Attendance was not saved. Fix the problems below and try again.")
        # Show the date that was typed when it is usable, otherwise today
        class_date = _safe_parse_date(request.POST.get("class_date")) or timezone.localdate()
    else:
        class_date, date_warning = _attendance_date_from_request(request)
        if date_warning:
            messages.warning(request, date_warning)
        existing = {
            record.student_id: record.status
            for record in Attendance.objects.filter(course=course, class_date=class_date)
        }
        form = AttendanceRegisterForm(
            initial={"class_date": class_date}, students=students, existing=existing
        )

    rows = [
        {
            "student": student,
            "field": form[form.field_name(student)],
            # Cumulative figures for the whole course, from what is saved so far
            "stats": attendance_for_student(student, course=course),
        }
        for student in students
    ]
    return render(
        request,
        "attendance/mark_register.html",
        {
            "lecturer": lecturer,
            "course": course,
            "class_date": class_date,
            "today": timezone.localdate(),
            "form": form,
            "rows": rows,
            "status_choices": Attendance.STATUS,
        },
    )


def _csv_safe(text):
    # Stops spreadsheet programs from running a name or title that starts like a formula
    return csv_safe(text)


@login_required
@lecturer_required
@require_GET
def export_marksheet_csv(request, course_id):
    lecturer = _current_lecturer(request)
    course = _owned_course(lecturer, course_id)

    assessments = list(course.assessments.order_by("id"))
    students = _enrolled_students(course)
    marks = {
        (mark.student_id, mark.assessment_id): mark.score
        for mark in AssessmentMark.objects.filter(assessment__course=course)
    }

    safe_code = re.sub(r"[^A-Za-z0-9_-]+", "_", course.course_code)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="marksheet_{safe_code}.csv"'

    writer = csv.writer(response)
    writer.writerow(
        ["Student ID", "Full Name"]
        + [_csv_safe(assessment.name) for assessment in assessments]
        + ["Final Calculated Mark"]
    )
    for student in students:
        scores = [marks.get((student.student_number, assessment.id)) for assessment in assessments]
        final_mark = weighted_average(zip(scores, (assessment.weight for assessment in assessments)))
        writer.writerow(
            [student.student_number, _csv_safe(student.user.get_full_name() or student.user.username)]
            + ["" if score is None else score for score in scores]
            + ["" if final_mark is None else final_mark]
        )
    return response


@login_required
@lecturer_required
@require_http_methods(["GET", "POST"])
def lecturer_publish_marks(request):
    lecturer = _current_lecturer(request)
    courses = _my_courses(lecturer)

    if request.method == "POST":
        assessment_id = request.POST.get("assessment_id")
        publish_flag = request.POST.get("publish")
        assessment = get_object_or_404(Assessment.objects.select_related("course"), pk=assessment_id)
        _owned_course(lecturer, assessment.course_id)
        if publish_flag == "1":
            assessment.published = True
            assessment.published_at = timezone.now()
            assessment.save(update_fields=["published", "published_at"])
            messages.success(
                request,
                f"Published {assessment.name} in {assessment.course.course_code}. Students can now see those marks.",
            )
        elif publish_flag == "0":
            assessment.published = False
            assessment.save(update_fields=["published"])
            messages.success(
                request,
                f"Unpublished {assessment.name} in {assessment.course.course_code}. Students will not see those marks.",
            )
        else:
            messages.error(request, "Choose Publish or Unpublish.")
        return redirect("lecturer_publish_marks")

    selected_code = (request.GET.get("course") or "").strip()
    assessments = Assessment.objects.filter(course__in=courses).select_related("course").order_by(
        "course__course_code", "id"
    )
    if selected_code:
        assessments = assessments.filter(course_id=selected_code)
    mark_counts = {
        row["assessment_id"]: row["total"]
        for row in AssessmentMark.objects.filter(assessment__in=assessments)
        .values("assessment_id")
        .annotate(total=Count("id"))
    }
    rows = [
        {
            "assessment": assessment,
            "mark_count": mark_counts.get(assessment.id, 0),
        }
        for assessment in assessments
    ]
    page_obj, querystring = paginate(request, rows)
    return render(
        request,
        "grades/publish.html",
        {
            "lecturer": lecturer,
            "courses": courses,
            "selected_course": selected_code,
            "page_obj": page_obj,
            "querystring": querystring,
        },
    )
