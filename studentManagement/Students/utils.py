"""
Shared helpers for EduTrack: user ID rules, South African percentage marks
(achievement levels 1-7), weighted course marks, attendance and conduct.

Marks are always percentages. There is no GPA and there are no A-F letter grades.
"""

import random
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db.models import Count

# ---------------------------------------------------------------------------
# User ID rules (same shape as the original app)
# ---------------------------------------------------------------------------

# Student S + 7 digits, Admin A + 7 digits, Lecture L + 7 digits.
STUDENT_ID_PATTERN = re.compile(r"S[0-9]{7}")
ADMIN_ID_PATTERN = re.compile(r"A[0-9]{7}")
LECTURE_ID_PATTERN = re.compile(r"L[0-9]{7}")

STUDENT_ID_RULE_TEXT = "Student IDs must start with S and have 7 digits."
ADMIN_ID_RULE_TEXT = "Admin IDs must start with A and have 7 digits."
LECTURE_ID_RULE_TEXT = "Lecture IDs must start with L and have 7 digits."
STAFF_ID_RULE_TEXT = "Admin IDs start with A. Lecture IDs start with L. Both have 7 digits."

# Password given to a new account when the admin does not type one.
# The force-password-change middleware makes the person replace it on first sign-in.
DEFAULT_PASSWORD = "Password123!"


def is_valid_student_number(user_id):
    """S plus 7 digits, for example S2104938."""
    return STUDENT_ID_PATTERN.fullmatch(str(user_id or "").strip()) is not None


def is_valid_admin_id(user_id):
    """A plus 7 digits, for example A0010001."""
    return ADMIN_ID_PATTERN.fullmatch(str(user_id or "").strip()) is not None


def is_valid_lecture_id(user_id):
    """L plus 7 digits, for example L0010002."""
    return LECTURE_ID_PATTERN.fullmatch(str(user_id or "").strip()) is not None


def is_valid_staff_id(user_id):
    """Admin (A) or Lecture (L) id."""
    return is_valid_admin_id(user_id) or is_valid_lecture_id(user_id)


def is_valid_user_id_for_role(user_id, role):
    if role == "student":
        return is_valid_student_number(user_id)
    if role == "admin":
        return is_valid_admin_id(user_id)
    if role == "lecturer":
        return is_valid_lecture_id(user_id)
    return False


def id_rule_text_for_role(role):
    if role == "student":
        return STUDENT_ID_RULE_TEXT
    if role == "admin":
        return ADMIN_ID_RULE_TEXT
    return LECTURE_ID_RULE_TEXT


def _generate_prefixed_id(prefix, already_taken):
    while True:
        candidate = prefix + "".join(str(random.randint(0, 9)) for _ in range(7))
        if not already_taken(candidate):
            return candidate


def generate_student_number():
    """Unused student number: S + 7 digits."""
    from .models import Student, User

    return _generate_prefixed_id(
        "S",
        lambda value: Student.objects.filter(student_number=value).exists()
        or User.objects.filter(username=value).exists(),
    )


def generate_staff_id(model):
    """Unused admin (A) or lecture (L) id."""
    from .models import Admin, User

    prefix = "A" if model is Admin else "L"
    return _generate_prefixed_id(
        prefix,
        lambda value: model.objects.filter(employee_id=value).exists()
        or User.objects.filter(username=value).exists(),
    )


def generate_user_id_for_role(role):
    from .models import Admin, Lecture

    if role == "student":
        return generate_student_number()
    if role == "admin":
        return generate_staff_id(Admin)
    if role == "lecturer":
        return generate_staff_id(Lecture)
    raise ValueError(f"Unknown role: {role}")


# ---------------------------------------------------------------------------
# Percentages and South African achievement levels
# ---------------------------------------------------------------------------

TWO_PLACES = Decimal("0.01")

# Each row is (lowest percentage, achievement level), checked from the top down
ACHIEVEMENT_LEVEL_BANDS = (
    (Decimal("80"), 7),
    (Decimal("70"), 6),
    (Decimal("60"), 5),
    (Decimal("50"), 4),
    (Decimal("40"), 3),
    (Decimal("30"), 2),
    (Decimal("0"), 1),
)

# Printed on the report page so a student can see what each level means
ACHIEVEMENT_LEVEL_LEGEND = (
    (7, "80 - 100"),
    (6, "70 - 79"),
    (5, "60 - 69"),
    (4, "50 - 59"),
    (3, "40 - 49"),
    (2, "30 - 39"),
    (1, "0 - 29"),
)

DISTINCTION_MIN = Decimal("75")
# The academic report page awards its distinction badge from 80% (achievement level 7)
REPORT_DISTINCTION_MIN = Decimal("80")
PASS_MIN = Decimal("50")
SUPPLEMENTARY_MIN = Decimal("40")

# Marks in EduTrack are percentages, so every assessment is marked out of 100.
# (There is no separate "max mark" column; bulk mark entry validates 0 <= mark <= this value.)
ASSESSMENT_MIN_MARK = Decimal("0")
ASSESSMENT_MAX_MARK = Decimal("100")

# Overall standing printed on the academic transcript
STANDING_DISTINCTION = "Distinction / Cum Laude"
STANDING_GOOD = "Good Standing"
STANDING_PROBATION = "Probation"
STANDING_NO_RESULTS = "No Results Yet"

OUTCOME_DISTINCTION = "Distinction"
OUTCOME_PASS = "Pass"
OUTCOME_SUPPLEMENTARY = "Supplementary Exam"
OUTCOME_FAIL = "Fail"


def parse_percentage(value):
    """
    Turn a value into a Decimal percentage from 0 to 100, rounded to 2 places.
    Returns None when the value is empty, not a number, or out of range.
    """
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        percent = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    if not percent.is_finite() or percent < 0 or percent > 100:
        return None
    return percent.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def achievement_level(percentage):
    """Return the achievement level (1 to 7) for a percentage, or None."""
    percent = parse_percentage(percentage)
    if percent is None:
        return None
    for lowest, level in ACHIEVEMENT_LEVEL_BANDS:
        if percent >= lowest:
            return level
    return 1


def is_distinction(percentage):
    """A mark of 75% or more is a distinction."""
    percent = parse_percentage(percentage)
    return percent is not None and percent >= DISTINCTION_MIN


def mark_outcome(percentage):
    """
    Return Distinction, Pass, Supplementary Exam or Fail for a percentage.
    50%+ is a pass, 40-49% earns a supplementary exam, and below 40% is a fail.
    """
    percent = parse_percentage(percentage)
    if percent is None:
        return None
    if percent >= DISTINCTION_MIN:
        return OUTCOME_DISTINCTION
    if percent >= PASS_MIN:
        return OUTCOME_PASS
    if percent >= SUPPLEMENTARY_MIN:
        return OUTCOME_SUPPLEMENTARY
    return OUTCOME_FAIL


def overall_standing(average):
    """
    Overall standing from a cumulative average:
    75+ is Distinction / Cum Laude, 50-74.99 is Good Standing, below 50 is Probation.
    Returns "No Results Yet" when the student has no marks at all.
    """
    percent = parse_percentage(average)
    if percent is None:
        return STANDING_NO_RESULTS
    if percent >= DISTINCTION_MIN:
        return STANDING_DISTINCTION
    if percent >= PASS_MIN:
        return STANDING_GOOD
    return STANDING_PROBATION


def describe_mark(percentage):
    """Bundle a percentage with its level and outcome so views can use it directly."""
    percent = parse_percentage(percentage)
    outcome = mark_outcome(percent)
    return {
        "percentage": percent,
        "level": achievement_level(percent),
        "outcome": outcome,
        "is_distinction": is_distinction(percent),
        "passed": outcome in (OUTCOME_DISTINCTION, OUTCOME_PASS) if outcome else None,
    }


def weighted_average(mark_and_weight_pairs):
    """
    Work out a weighted average from (percentage, weight) pairs.
    Pairs with no mark yet are skipped, so the weights of the marked
    assessments are re-scaled to add up to 100%.
    Returns None when nothing has been marked.
    """
    total_weight = Decimal("0")
    total_points = Decimal("0")
    for percentage, weight in mark_and_weight_pairs:
        percent = parse_percentage(percentage)
        weight = Decimal(str(weight or 0))
        if percent is None or weight <= 0:
            continue
        total_weight += weight
        total_points += percent * weight
    if total_weight == 0:
        return None
    return (total_points / total_weight).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def course_mark_summary(student, course, published_only=True, date_from=None, date_to=None):
    """
    Collect one student's assessment marks for one course and work out
    the weighted final mark, level and outcome.
    Students, transcripts and reports only count published assessments.
    Lecturers pass published_only=False so they can still enter draft marks.
    """
    marks_qs = student.assessment_marks.filter(assessment__course=course)
    assessments_qs = course.assessments.order_by("id")
    if published_only:
        marks_qs = marks_qs.filter(assessment__published=True)
        assessments_qs = assessments_qs.filter(published=True)
    if date_from:
        marks_qs = marks_qs.filter(date_recorded__gte=date_from)
    if date_to:
        marks_qs = marks_qs.filter(date_recorded__lte=date_to)

    saved_marks = {row.assessment_id: row.score for row in marks_qs}

    assessment_rows = []
    marked_weight = Decimal("0")
    for assessment in assessments_qs:
        score = saved_marks.get(assessment.id)
        if score is not None:
            marked_weight += assessment.weight
        assessment_rows.append(
            {
                "assessment_id": assessment.id,
                "name": assessment.name,
                "weight": assessment.weight,
                "score": score,
                "published": assessment.published,
            }
        )

    final_mark = weighted_average((row["score"], row["weight"]) for row in assessment_rows)
    summary = describe_mark(final_mark)
    summary.update(
        {
            "course_code": course.course_code,
            "course_name": course.course_name,
            "credits": course.credits,
            "assessments": assessment_rows,
            "marked_weight": marked_weight,
            "final_mark": final_mark,
        }
    )
    return summary


# ---------------------------------------------------------------------------
# Attendance
# ---------------------------------------------------------------------------

ATTENDANCE_SUB_MINIMUM = Decimal("80")

ATTENDANCE_PRESENT = "P"
ATTENDANCE_LATE = "L"
ATTENDANCE_ABSENT = "A"
ATTENDANCE_EXCUSED = "E"


def attendance_percentage(present, late, absent):
    """
    (Present + Late) / (Present + Late + Absent) as a percentage.
    Excused sessions are left out completely: they are not in the top (the student was not
    "attended") and not in the bottom (the student is not penalised), so an excused
    class neither helps nor hurts the percentage.
    Returns None when there are no sessions that count.
    """
    counted = present + late + absent
    if counted == 0:
        return None
    return (Decimal(present + late) * 100 / Decimal(counted)).quantize(
        TWO_PLACES, rounding=ROUND_HALF_UP
    )


def attendance_summary(records):
    """
    Count attendance records (a queryset) and report the percentage and
    whether the student meets the 80% sub-minimum.
    """
    counts = {row["status"]: row["total"] for row in records.values("status").annotate(total=Count("id"))}
    present = counts.get(ATTENDANCE_PRESENT, 0)
    late = counts.get(ATTENDANCE_LATE, 0)
    absent = counts.get(ATTENDANCE_ABSENT, 0)
    excused = counts.get(ATTENDANCE_EXCUSED, 0)

    counted = present + late + absent
    # Compare with whole numbers so rounding can never change the answer
    meets_minimum = None
    if counted:
        meets_minimum = (present + late) * 100 >= ATTENDANCE_SUB_MINIMUM * counted

    return {
        "present": present,
        "late": late,
        "absent": absent,
        "excused": excused,
        "counted": counted,
        "percentage": attendance_percentage(present, late, absent),
        "minimum": ATTENDANCE_SUB_MINIMUM,
        "meets_minimum": meets_minimum,
    }


def attendance_for_student(student, course=None, date_from=None, date_to=None):
    """Attendance summary for a student, for one course or across all courses."""
    records = student.attendance.all()
    if course is not None:
        records = records.filter(course=course)
    if date_from:
        records = records.filter(class_date__gte=date_from)
    if date_to:
        records = records.filter(class_date__lte=date_to)
    return attendance_summary(records)


# ---------------------------------------------------------------------------
# Conduct
# ---------------------------------------------------------------------------

CONDUCT_START_SCORE = 100
CONDUCT_MIN_SCORE = 0
CONDUCT_MAX_SCORE = 100
CONDUCT_GOOD_STANDING_MIN = 80
CONDUCT_FAIR_MIN = 60

CONDUCT_GOOD_STANDING = "Good Standing"
CONDUCT_FAIR = "Fair"
CONDUCT_AT_RISK = "At Risk"

# The most points a lecturer can add or remove in one entry
CONDUCT_MAX_POINTS_PER_ENTRY = 100


def calculate_conduct_score(point_changes):
    """
    Start at 100 and apply each change in order (merits are positive, demerits
    are negative). The score never goes below 0 or above 100.
    """
    score = CONDUCT_START_SCORE
    for change in point_changes:
        score = max(CONDUCT_MIN_SCORE, min(CONDUCT_MAX_SCORE, score + int(change)))
    return score


def conduct_status_for_score(score):
    """80+ is Good Standing, 60-79 is Fair, anything lower is At Risk."""
    if score >= CONDUCT_GOOD_STANDING_MIN:
        return CONDUCT_GOOD_STANDING
    if score >= CONDUCT_FAIR_MIN:
        return CONDUCT_FAIR
    return CONDUCT_AT_RISK


def conduct_summary_for_student(student):
    """Return the student's current conduct score and status."""
    changes = student.disciplinary_records.order_by("id").values_list("points", flat=True)
    score = calculate_conduct_score(changes)
    return {"score": score, "status": conduct_status_for_score(score)}


# ---------------------------------------------------------------------------
# JSON helpers for charts
# ---------------------------------------------------------------------------


def to_float(value):
    """Turn a Decimal into a plain float for JSON. None stays None."""
    return float(value) if value is not None else None


def attendance_to_json(summary):
    """Make an attendance summary safe to send as JSON."""
    return {
        "present": summary["present"],
        "late": summary["late"],
        "absent": summary["absent"],
        "excused": summary["excused"],
        "counted": summary["counted"],
        "percentage": to_float(summary["percentage"]),
        "minimum": to_float(summary["minimum"]),
        "meets_minimum": summary["meets_minimum"],
    }


def course_summary_to_json(summary):
    """Make a course mark summary safe to send as JSON."""
    return {
        "course_code": summary["course_code"],
        "course_name": summary["course_name"],
        "credits": summary["credits"],
        "final_mark": to_float(summary["final_mark"]),
        "level": summary["level"],
        "outcome": summary["outcome"],
        "is_distinction": summary["is_distinction"],
        "marked_weight": to_float(summary["marked_weight"]),
        "assessments": [
            {
                "name": row["name"],
                "weight": to_float(row["weight"]),
                "score": to_float(row["score"]),
            }
            for row in summary["assessments"]
        ],
    }
