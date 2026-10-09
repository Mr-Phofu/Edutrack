from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from ..decorators import lecturer_required
from ..forms import AssessmentForm, ConductLogForm, MarkEntryForm
from ..models import AssessmentMark, Course, DisciplinaryHistory, Enrollment, Lecture
from ..utils import (
    attendance_for_student,
    conduct_summary_for_student,
    course_mark_summary,
)


def _current_lecturer(request):
    # The signed-in lecturer's own record
    return get_object_or_404(Lecture.objects.select_related("user"), user=request.user)


def _my_courses(lecturer):
    # Only the courses this lecturer has been assigned to
    return Course.objects.filter(lecture=lecturer).order_by("course_code")


@lecturer_required
def roster_view(request):
    """
    # This section allows for: Showing a lecturer the students enrolled in the courses they teach, with each student's weighted final mark, attendance and conduct. A lecturer can pick one course or search by student number, and only ever sees their own courses. Only lecturers can open it.
    """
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
                "marks": course_mark_summary(student, enrollment.course),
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
    """
    # This section allows for: Letting a lecturer set up an assessment (like a test or exam) for one of their courses and say how much it counts towards the final mark. The weights in one course cannot add up to more than 100%. Only lecturers can open it.
    """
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
    """
    # This section allows for: Letting a lecturer type in or fix a student's percentage mark (0 to 100) for an assessment in a course they teach. The student must be enrolled in that course. Only lecturers can open it.
    """
    lecturer = _current_lecturer(request)
    courses = _my_courses(lecturer)
    form = MarkEntryForm(request.POST or None, lecturer=lecturer)

    if request.method == "POST" and form.is_valid():
        student = form.cleaned_data["student"]
        assessment = form.cleaned_data["assessment"]
        percentage = form.cleaned_data["percentage"]

        with transaction.atomic():
            AssessmentMark.objects.update_or_create(
                student=student,
                assessment=assessment,
                defaults={"percentage": percentage, "recorded_by": lecturer},
            )

        # Show the student's updated final mark straight away
        summary = course_mark_summary(student, assessment.course)
        messages.success(
            request,
            f"Saved {percentage}% for {student.student_number} in {assessment.name}. "
            f"Final mark so far: {summary['final_mark']}% "
            f"(Level {summary['level']}, {summary['outcome']}).",
        )
        return redirect("lecturer_mark_entry")

    return render(
        request,
        "grades/entry_grid.html",
        {
            "lecturer": lecturer,
            "courses": courses,
            "mark_form": form,
            "assessment_form": AssessmentForm(lecturer=lecturer),
        },
    )


@lecturer_required
@require_http_methods(["GET", "POST"])
def conduct_log_view(request):
    """
    # This section allows for: Letting a lecturer record good or bad behaviour for a student in one of their courses. A positive number of points adds to the conduct score and a negative number takes points away. The score starts at 100 and stays between 0 and 100. Only lecturers can open it.
    """
    lecturer = _current_lecturer(request)
    form = ConductLogForm(request.POST or None, lecturer=lecturer)

    if request.method == "POST" and form.is_valid():
        student = form.cleaned_data["student"]
        with transaction.atomic():
            DisciplinaryHistory.objects.create(
                student=student,
                description=form.cleaned_data["description"],
                action_taken=form.cleaned_data["action_taken"],
                points=form.cleaned_data["points"],
                logged_by=lecturer,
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
