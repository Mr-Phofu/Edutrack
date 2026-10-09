from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import (
    Admin,
    Assessment,
    AssessmentMark,
    Attendance,
    AuditLog,
    Course,
    DisciplinaryHistory,
    Enrollment,
    Lecture,
    Student,
    User,
)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "role", "first_name", "last_name", "is_staff", "is_archived")
    list_filter = ("role", "is_staff", "is_superuser", "is_active", "is_archived")
    fieldsets = DjangoUserAdmin.fieldsets + (("EduTrack role", {"fields": ("role", "is_archived", "archived_at")}),)
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (("EduTrack role", {"fields": ("role",)}),)


class _OptionalIdOnAddMixin:
    """Blank ID on add: the model save() method generates one."""

    id_field_name = ""
    id_help_text = ""

    def get_form(self, request, obj=None, **kwargs):
        form = super().get_form(request, obj, **kwargs)
        if obj is None and self.id_field_name in form.base_fields:
            form.base_fields[self.id_field_name].required = False
            form.base_fields[self.id_field_name].help_text = self.id_help_text
        return form


@admin.register(Admin)
class AdminProfileAdmin(_OptionalIdOnAddMixin, admin.ModelAdmin):
    id_field_name = "employee_id"
    id_help_text = "Leave blank to generate an 8-digit staff ID (starts with 2 or 3)."
    list_display = ("employee_id", "user", "office_number")
    search_fields = ("employee_id", "user__email")


@admin.register(Lecture)
class LectureAdmin(_OptionalIdOnAddMixin, admin.ModelAdmin):
    id_field_name = "employee_id"
    id_help_text = "Leave blank to generate an 8-digit staff ID (starts with 2 or 3)."
    list_display = ("employee_id", "user", "department")
    search_fields = ("employee_id", "user__email")


@admin.register(Student)
class StudentAdmin(_OptionalIdOnAddMixin, admin.ModelAdmin):
    id_field_name = "student_number"
    id_help_text = "Leave blank to generate an 8-digit student number (starts with 4 or 5)."
    list_display = ("student_number", "phone_number", "user", "student_email")
    search_fields = ("student_number", "phone_number", "user__email")

    @admin.display(description="Email")
    def student_email(self, student):
        return student.user.email


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("course_code", "course_name", "lecture", "credits", "max_capacity", "is_archived")
    list_filter = ("is_archived",)
    search_fields = ("course_code", "course_name")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "enrollment_date")


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("course", "name", "weight", "published")
    list_filter = ("course", "published")


@admin.register(AssessmentMark)
class AssessmentMarkAdmin(admin.ModelAdmin):
    list_display = ("student", "assessment", "percentage", "recorded_by", "date_recorded")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "class_date", "status")
    list_filter = ("status", "course")


@admin.register(DisciplinaryHistory)
class DisciplinaryHistoryAdmin(admin.ModelAdmin):
    list_display = ("student", "incident_date", "points", "action_taken", "logged_by")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "actor", "action", "target_type", "target_id", "ip_address")
    list_filter = ("action",)
    search_fields = ("actor__username", "target_id", "details")
    readonly_fields = ("timestamp", "actor", "action", "target_type", "target_id", "details", "ip_address")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
