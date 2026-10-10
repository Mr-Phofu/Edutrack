"""
Archive users and courses that are 5 years old, then delete ones
that have already been archived for 5 years.

A row that is only just archived stays in the database. It is deleted
on a later run, once archived_at is 5 years old. Younger rows are left
alone, and the last active admin is never archived or deleted.
"""

from django.db import transaction
from django.utils import timezone

from .models import Course, User

RETENTION_YEARS = 5


def _years_ago(moment, years):
    try:
        return moment.replace(year=moment.year - years)
    except ValueError:
        # 29 February has no match in the earlier year
        return moment.replace(year=moment.year - years, day=28)


def retention_cutoff():
    now = timezone.now()
    return _years_ago(now, RETENTION_YEARS)


def _is_last_working_admin(user):
    # The last admin who can still sign in (active and not archived).
    if user.role != User.ROLE_ADMIN or not user.is_active or user.is_archived:
        return False
    others = User.objects.filter(role=User.ROLE_ADMIN, is_active=True, is_archived=False).exclude(pk=user.pk)
    return not others.exists()


def _is_last_active_admin(user):
    # Do not delete the only admin account that is still marked active.
    if user.role != User.ROLE_ADMIN or not user.is_active:
        return False
    others = User.objects.filter(role=User.ROLE_ADMIN, is_active=True).exclude(pk=user.pk)
    return not others.exists()


@transaction.atomic
def archive_expired():
    """
    Archive aged users and courses, then delete records archived for 5 years.
    Returns counts so a test can see both steps.
    """
    cutoff = retention_cutoff()
    now = timezone.now()

    users_archived = 0
    old_users = User.objects.filter(date_joined__lte=cutoff, is_archived=False).order_by("username")
    for user in old_users.iterator():
        if _is_last_working_admin(user):
            continue
        User.objects.filter(pk=user.pk).update(is_archived=True, archived_at=now)
        users_archived += 1

    old_courses = Course.objects.filter(created_at__lte=cutoff, is_archived=False)
    courses_archived = old_courses.update(is_archived=True, archived_at=now)

    users_deleted = 0
    doomed_ids = list(
        User.objects.filter(is_archived=True, archived_at__isnull=False, archived_at__lte=cutoff).values_list(
            "pk", flat=True
        )
    )
    for user in User.objects.filter(pk__in=doomed_ids):
        if _is_last_active_admin(user):
            continue
        user.delete()
        users_deleted += 1

    doomed_courses = Course.objects.filter(is_archived=True, archived_at__isnull=False, archived_at__lte=cutoff)
    courses_deleted = doomed_courses.count()
    doomed_courses.delete()

    return {
        "users_archived": users_archived,
        "users_deleted": users_deleted,
        "courses_archived": courses_archived,
        "courses_deleted": courses_deleted,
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
