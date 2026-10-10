from django.core.management.base import BaseCommand

from Students.retention import archive_expired


class Command(BaseCommand):
    help = "Archive users and courses that are 5 years old, then delete ones archived for 5 years."

    def handle(self, *args, **options):
        result = archive_expired()
        self.stdout.write(
            "Archived {users_archived} user(s) and {courses_archived} course(s). "
            "Deleted {users_deleted} user(s) and {courses_deleted} course(s) "
            "that were already archived for 5 years.".format(**result)
        )
