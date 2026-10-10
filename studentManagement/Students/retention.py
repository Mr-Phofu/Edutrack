"""
Archive records older than 5 years, then delete them.

Users and courses are flagged (is_archived, archived_at) and then removed
when that archive point is already more than 5 years ago. Attendance, marks,
conduct and enrolments have no archive flag, so those rows are deleted
once their own date is more than 5 years ago.

The last active admin is left alone so the school still has a sign-in.
"""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import AssessmentMark, Attendance, Course, DisciplinaryHistory, Enrollment, User

RETENTION_YEARS = 5


def _years_ago(moment, years):
    try:
        return moment.replace(year=moment.year - years)
    except ValueError:
        # 29 February has no match in the earlier year
        return moment.replace(year=moment.year - years, day=28)


def retention_cutoff():
    """Datetime and date that a record must be older than."""
    now = timezone.now()
    today = timezone.localdate()
    return _years_ago(now, RETENTION_YEARS), _years_ago(today, RETENTION_YEARS)


def _protected_admin_ids():
    # Archiving the only working admin would lock the school out
    active = User.objects.filter(role=User.ROLE_ADMIN, is_active=True, is_archived=False)
    if active.count() <= 1:
        return list(active.values_list("pk", flat=True))
    return []


def _archive_users(cutoff_dt, protected_ids):
    queryset = User.objects.filter(date_joined__lt=cutoff_dt, is_archived=False).exclude(pk__in=protected_ids)
    archived = 0
    for user in queryset.iterator():
        User.objects.filter(pk=user.pk).update(is_archived=True, archived_at=user.date_joined)
        archived += 1
    return archived


def _archive_courses(cutoff_dt):
    queryset = Course.objects.filter(created_at__lt=cutoff_dt, is_archived=False)
    archived = 0
    for course in queryset.iterator():
        Course.objects.filter(pk=course.pk).update(is_archived=True, archived_at=course.created_at)
        archived += 1
    return archived


@transaction.atomic
def archive_expired():
    """
    Archive aged users and courses, then delete anything past the 5-year point.
    Returns counts so a test can see both steps.
    """
    cutoff_dt, cutoff_date = retention_cutoff()
    protected_ids = _protected_admin_ids()

    users_archived = _archive_users(cutoff_dt, protected_ids)
    courses_archived = _archive_courses(cutoff_dt)

    # Dated rows that have no archive flag are removed once they are past 5 years.
    # Do this before the user and course deletes so those counts are the aged rows.
    attendance_deleted, _ = Attendance.objects.filter(class_date__lt=cutoff_date).delete()
    marks_deleted, _ = AssessmentMark.objects.filter(date_recorded__lt=cutoff_date).delete()
    conduct_deleted, _ = DisciplinaryHistory.objects.filter(incident_date__lt=cutoff_date).delete()
    enrolments_deleted, _ = Enrollment.objects.filter(enrollment_date__lt=cutoff_date).delete()

    users_to_delete = User.objects.filter(
        Q(date_joined__lt=cutoff_dt) | Q(is_archived=True, archived_at__lt=cutoff_dt)
    ).exclude(pk__in=protected_ids)
    users_deleted = users_to_delete.count()
    users_to_delete.delete()

    courses_to_delete = Course.objects.filter(
        Q(created_at__lt=cutoff_dt) | Q(is_archived=True, archived_at__lt=cutoff_dt)
    )
    courses_deleted = courses_to_delete.count()
    courses_to_delete.delete()

    return {
        "users_archived": users_archived,
        "users_deleted": users_deleted,
        "courses_archived": courses_archived,
        "courses_deleted": courses_deleted,
        "attendance_deleted": attendance_deleted,
        "marks_deleted": marks_deleted,
        "conduct_deleted": conduct_deleted,
        "enrolments_deleted": enrolments_deleted,
    }


def maybe_run_auto_archive():
    """
    Run archive_expired at most once per day.
    Does nothing when AUTO_ARCHIVE is off (the test runner).
    """
    from django.conf import settings
    from django.core.cache import cache

    if not getattr(settings, "AUTO_ARCHIVE", True):
        return None
    today = timezone.localdate().isoformat()
    key = "edutrack_auto_archive_day"
    if cache.get(key) == today:
        return None
    cache.set(key, today, 60 * 60 * 26)
    return archive_expired()
