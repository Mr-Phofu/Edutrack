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
# User ID rules
# ---------------------------------------------------------------------------

# Every ID is exactly 8 digits.
# Students: first digit 4 or 5 (for example 42104938)
STUDENT_ID_PATTERN = re.compile(r"[45][0-9]{7}")
# Lecturers and admins: first digit 2 or 3 (for example 20010001)
STAFF_ID_PATTERN = re.compile(r"[23][0-9]{7}")

STUDENT_ID_FIRST_DIGITS = ("4", "5")
STAFF_ID_FIRST_DIGITS = ("2", "3")
STUDENT_ID_LENGTH = 8
STAFF_ID_LENGTH = 8

STUDENT_ID_RULE_TEXT = "Student IDs must be 8 digits and start with 4 or 5."
STAFF_ID_RULE_TEXT = "Lecturer and admin IDs must be 8 digits and start with 2 or 3."

# Password given to a new account when the admin does not type one.
# The force-password-change middleware makes the person replace it on first sign-in.
DEFAULT_PASSWORD = "Password123!"


def is_valid_student_number(user_id):
    """Return True when the ID is 8 digits starting with 4 or 5."""
    # Note: "\d" is avoided on purpose because it also matches non-ASCII digits.
    return STUDENT_ID_PATTERN.fullmatch(str(user_id or "").strip()) is not None


def is_valid_staff_id(user_id):
    """Return True when the ID is 8 digits starting with 2 or 3."""
    return STAFF_ID_PATTERN.fullmatch(str(user_id or "").strip()) is not None


def is_valid_user_id_for_role(user_id, role):
    """
    Check that the ID shape matches the role.
    Students need a student ID. Lecturers and admins need a staff ID.
    """
    if role == "student":
        return is_valid_student_number(user_id)
    if role in ("lecturer", "admin"):
        return is_valid_staff_id(user_id)
    return False


def id_rule_text_for_role(role):
    """Return the human-readable ID rule for a role."""
    if role == "student":
        return STUDENT_ID_RULE_TEXT
    return STAFF_ID_RULE_TEXT


def _generate_numeric_id(first_digits, length, already_taken):
    # Keep picking random numbers until we find one nobody is using yet
    while True:
        candidate = random.choice(first_digits) + "".join(
            str(random.randint(0, 9)) for _ in range(length - 1)
        )
        if not already_taken(candidate):
            return candidate


def generate_student_number():
    """Create an unused 8-digit student number that starts with 4 or 5."""
    from .models import Student, User  # imported here to avoid a circular import

    return _generate_numeric_id(
        STUDENT_ID_FIRST_DIGITS,
        STUDENT_ID_LENGTH,
        lambda value: Student.objects.filter(student_number=value).exists()
        or User.objects.filter(username=value).exists(),
    )


def generate_staff_id(model):
    """Create an unused 8-digit staff ID that starts with 2 or 3."""
    from .models import User  # imported here to avoid a circular import

    return _generate_numeric_id(
        STAFF_ID_FIRST_DIGITS,
        STAFF_ID_LENGTH,
        lambda value: model.objects.filter(employee_id=value).exists()
        or User.objects.filter(username=value).exists(),
    )


def generate_user_id_for_role(role):
    """Unused 8-digit ID that matches the role prefix rules."""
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


def course_mark_summary(student, course, published_only=True):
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

    saved_marks = {row.assessment_id: row.percentage for row in marks_qs}

    assessment_rows = []
    marked_weight = Decimal("0")
    for assessment in assessments_qs:
        percentage = saved_marks.get(assessment.id)
        if percentage is not None:
            marked_weight += assessment.weight
        assessment_rows.append(
            {
                "assessment_id": assessment.id,
                "name": assessment.name,
                "weight": assessment.weight,
                "percentage": percentage,
                "published": assessment.published,
            }
        )

    final_mark = weighted_average((row["percentage"], row["weight"]) for row in assessment_rows)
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


def attendance_for_student(student, course=None):
    """Attendance summary for a student, for one course or across all courses."""
    records = student.attendance.all()
    if course is not None:
        records = records.filter(course=course)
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
                "percentage": to_float(row["percentage"]),
            }
            for row in summary["assessments"]
        ],
    }
