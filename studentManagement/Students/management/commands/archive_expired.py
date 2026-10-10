from django.core.management.base import BaseCommand

from Students.retention import archive_expired


class Command(BaseCommand):
    help = "Archive records older than 5 years, then delete those past the archive point."

    def handle(self, *args, **options):
        result = archive_expired()
        self.stdout.write(
            "Archived {users_archived} user(s) and {courses_archived} course(s), "
            "then deleted {users_deleted} user(s) and {courses_deleted} course(s). "
            "Also deleted {attendance_deleted} attendance row(s), {marks_deleted} mark(s), "
            "{conduct_deleted} conduct row(s) and {enrolments_deleted} enrolment(s).".format(**result)
        )
