"""
Query helpers for the system-wide search screen (FR09).

Filters run in the database (with indexes on searchable fields). Attendance and
mark ranges use subqueries so joins do not multiply the counts.
"""

from django.db.models import Avg, Count, DecimalField, Exists, FloatField, IntegerField, OuterRef, Q, Subquery, Value
from django.db.models.functions import Coalesce

from .models import AssessmentMark, Attendance, Course, Enrollment, Lecture, Student, User
from .utils import attendance_for_student, course_mark_summary

ENTITY_STUDENT = "student"
ENTITY_LECTURER = "lecturer"
ENTITY_COURSE = "course"


def _count_for_student(queryset):
    # One aggregated count per student, used as a Subquery so other joins cannot inflate it
    return Coalesce(
        Subquery(
            queryset.order_by().values("student_id").annotate(_total=Count("id")).values("_total")[:1],
            output_field=IntegerField(),
        ),
        Value(0),
    )


def _avg_mark_for_student(queryset):
    return Subquery(
        queryset.order_by().values("student_id").annotate(_avg=Avg("score")).values("_avg")[:1],
        output_field=DecimalField(max_digits=7, decimal_places=2),
    )


def _attendance_percent_expression(present_alias="present_n", late_alias="late_n", absent_alias="absent_n"):
    # (Present + Late) / (Present + Late + Absent) * 100, or NULL when nothing counts
    from django.db.models import Case, ExpressionWrapper, F, When

    counted = F(present_alias) + F(late_alias) + F(absent_alias)
    return Case(
        When(**{present_alias: 0, late_alias: 0, absent_alias: 0}, then=Value(None)),
        default=ExpressionWrapper(
            (F(present_alias) + F(late_alias)) * Value(100.0) / counted,
            output_field=FloatField(),
        ),
        output_field=FloatField(),
    )


def _apply_archived_filter(qs, archived, user_lookup=None):
    """Default lists hide archived rows; 'include' keeps them; 'only' shows archived."""
    field = "is_archived" if user_lookup is None else f"{user_lookup}__is_archived"
    if archived == "only":
        return qs.filter(**{field: True})
    if archived == "include":
        return qs
    return qs.filter(**{field: False})


def visible_courses(user, archived=""):
    """Courses the signed-in person is allowed to search. Lecturers only see their own."""
    courses = Course.objects.select_related("lecture", "lecture__user").order_by("course_code")
    if user.role == User.ROLE_LECTURER:
        courses = courses.filter(lecture__user=user)
    return _apply_archived_filter(courses, archived)


def search_students(filters, user):
    """
    Students matching the GET filters.
    A lecturer only sees students enrolled in their own courses.
    """
    course = filters.get("course")
    text = filters.get("q") or ""
    department = filters.get("department") or ""
    enrolment = filters.get("enrolment") or ""
    role = filters.get("role") or ""
    att_min = filters.get("att_min")
    att_max = filters.get("att_max")
    mark_min = filters.get("mark_min")
    mark_max = filters.get("mark_max")

    if role and role != User.ROLE_STUDENT:
        return Student.objects.none()

    qs = Student.objects.select_related("user")
    qs = _apply_archived_filter(qs, filters.get("archived") or "", user_lookup="user")

    if user.role == User.ROLE_LECTURER:
        qs = qs.filter(Exists(Enrollment.objects.filter(student_id=OuterRef("pk"), course__lecture__user=user)))
        if enrolment == "not_enrolled":
            return Student.objects.none()

    if course is not None:
        qs = qs.filter(Exists(Enrollment.objects.filter(student_id=OuterRef("pk"), course=course)))
    elif enrolment == "enrolled":
        qs = qs.filter(Exists(Enrollment.objects.filter(student_id=OuterRef("pk"))))
    elif enrolment == "not_enrolled":
        qs = qs.filter(~Exists(Enrollment.objects.filter(student_id=OuterRef("pk"))))

    if department:
        qs = qs.filter(
            Exists(Enrollment.objects.filter(student_id=OuterRef("pk"), course__lecture__department=department))
        )

    if text:
        qs = qs.filter(
            Q(student_number__icontains=text)
            | Q(user__first_name__icontains=text)
            | Q(user__last_name__icontains=text)
            | Q(user__username__icontains=text)
            | Q(user__email__icontains=text)
        )

    needs_stats = any(value is not None for value in (att_min, att_max, mark_min, mark_max))
    if needs_stats:
        attendance_base = Attendance.objects.filter(student_id=OuterRef("pk"))
        marks_base = AssessmentMark.objects.filter(student_id=OuterRef("pk"), assessment__published=True)
        if course is not None:
            attendance_base = attendance_base.filter(course=course)
            marks_base = marks_base.filter(assessment__course=course)
        qs = qs.annotate(
            present_n=_count_for_student(attendance_base.filter(status=Attendance.STATUS_PRESENT)),
            late_n=_count_for_student(attendance_base.filter(status=Attendance.STATUS_LATE)),
            absent_n=_count_for_student(attendance_base.filter(status=Attendance.STATUS_ABSENT)),
            avg_mark=_avg_mark_for_student(marks_base),
        ).annotate(att_pct=_attendance_percent_expression())
        if att_min is not None:
            qs = qs.filter(att_pct__gte=att_min)
        if att_max is not None:
            qs = qs.filter(att_pct__lte=att_max)
        if mark_min is not None:
            qs = qs.filter(avg_mark__gte=mark_min)
        if mark_max is not None:
            qs = qs.filter(avg_mark__lte=mark_max)

    return qs.order_by("student_number")


def search_lecturers(filters, user):
    """Lecturers matching the filters. A lecturer only sees their own row."""
    text = filters.get("q") or ""
    department = filters.get("department") or ""
    role = filters.get("role") or ""
    course = filters.get("course")

    if role and role != User.ROLE_LECTURER:
        return Lecture.objects.none()

    qs = Lecture.objects.select_related("user")
    qs = _apply_archived_filter(qs, filters.get("archived") or "", user_lookup="user")
    if user.role == User.ROLE_LECTURER:
        qs = qs.filter(user=user)

    if department:
        qs = qs.filter(department=department)
    if course is not None:
        qs = qs.filter(courses=course)
    if text:
        qs = qs.filter(
            Q(employee_id__icontains=text)
            | Q(user__first_name__icontains=text)
            | Q(user__last_name__icontains=text)
            | Q(user__username__icontains=text)
            | Q(user__email__icontains=text)
        )
    return qs.order_by("employee_id")


def search_courses(filters, user):
    """Courses matching the filters. A lecturer only sees courses assigned to them."""
    qs = visible_courses(user, archived=filters.get("archived") or "")
    text = filters.get("q") or ""
    department = filters.get("department") or ""
    course = filters.get("course")

    if course is not None:
        qs = qs.filter(pk=course.pk)
    if department:
        qs = qs.filter(lecture__department=department)
    if text:
        qs = qs.filter(
            Q(course_code__icontains=text)
            | Q(course_name__icontains=text)
            | Q(lecture__employee_id__icontains=text)
            | Q(lecture__user__first_name__icontains=text)
            | Q(lecture__user__last_name__icontains=text)
        )
    return qs.order_by("course_code")


def search_student_directory(filters):
    """
    Other students a signed-in student may look up.
    Name or User ID, course, and enrolment status. Archived accounts stay hidden.
    """
    qs = Student.objects.filter(user__is_archived=False).select_related("user")
    text = (filters.get("q") or "").strip()
    course = filters.get("course")
    status = filters.get("enrollment_status") or ""

    if text:
        qs = qs.filter(
            Q(student_number__icontains=text)
            | Q(user__first_name__icontains=text)
            | Q(user__last_name__icontains=text)
            | Q(user__username__icontains=text)
        )
    if course is not None:
        qs = qs.filter(enrollment__course=course)
    if status:
        qs = qs.filter(enrollment_status=status)
    return qs.order_by("student_number").distinct()


def directory_rows(students):
    """Rows for the student directory. No marks and no admin links."""
    rows = []
    for student in students:
        enrolments = list(student.enrollment.select_related("course").order_by("course__course_code"))
        rows.append(
            {
                "id": student.student_number,
                "name": student.user.get_full_name() or student.user.username,
                "status": student.get_enrollment_status_display(),
                "courses": ", ".join(row.course.course_code for row in enrolments) or "Not enrolled",
            }
        )
    return rows


def student_result_rows(students, course=None):
    """Display rows for one page of students (attendance and mark for the selected course, or overall)."""
    rows = []
    for student in students:
        attend = attendance_for_student(student, course=course)
        mark = None
        if course is not None:
            summary = course_mark_summary(student, course)
            mark = summary["final_mark"]
        else:
            percents = list(
                student.assessment_marks.filter(assessment__published=True).values_list("score", flat=True)
            )
            if percents:
                mark = sum(percents) / len(percents)
        enrolments = list(student.enrollment.select_related("course").order_by("course__course_code"))
        rows.append(
            {
                "kind": ENTITY_STUDENT,
                "id": student.student_number,
                "name": student.user.get_full_name() or student.user.username,
                "detail": ", ".join(row.course.course_code for row in enrolments) or "Not enrolled",
                "attendance": attend["percentage"],
                "mark": mark,
                "user_id": student.user.username,
                "open_kind": "user",
            }
        )
    return rows


def lecturer_result_rows(lecturers):
    rows = []
    for lecturer in lecturers:
        courses = list(lecturer.courses.order_by("course_code").values_list("course_code", flat=True))
        rows.append(
            {
                "kind": ENTITY_LECTURER,
                "id": lecturer.employee_id,
                "name": lecturer.user.get_full_name() or lecturer.user.username,
                "detail": lecturer.get_department_display(),
                "extra": ", ".join(courses) or "No courses",
                "user_id": lecturer.user.username,
                "open_kind": "user",
            }
        )
    return rows


def course_result_rows(courses):
    rows = []
    for course in courses:
        lecturer = course.lecture
        rows.append(
            {
                "kind": ENTITY_COURSE,
                "id": course.course_code,
                "name": course.course_name or course.course_code,
                "detail": (
                    lecturer.user.get_full_name() or lecturer.employee_id if lecturer else "No lecturer assigned"
                ),
                "extra": f"{course.credits} credits",
                "user_id": "",
                "open_kind": "course",
            }
        )
    return rows
