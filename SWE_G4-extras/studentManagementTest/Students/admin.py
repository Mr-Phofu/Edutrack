from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import (
    Admin,
    Assessment,
    AssessmentMark,
    Attendance,
    Course,
    DisciplinaryHistory,
    Enrollment,
    Lecture,
    Student,
    User,
)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "role", "first_name", "last_name", "is_staff")
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
    fieldsets = DjangoUserAdmin.fieldsets + (("EduTrack role", {"fields": ("role",)}),)
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (("EduTrack role", {"fields": ("role",)}),)


@admin.register(Admin)
class AdminProfileAdmin(admin.ModelAdmin):
    list_display = ("employee_id", "user", "office_number")
    search_fields = ("employee_id", "user__email")


@admin.register(Lecture)
class LectureAdmin(admin.ModelAdmin):
    list_display = ("employee_id", "user", "department")
    search_fields = ("employee_id", "user__email")


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("student_number", "phone_number", "user", "student_email")
    search_fields = ("student_number", "phone_number", "user__email")

    @admin.display(description="Email")
    def student_email(self, student):
        return student.user.email


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("course_code", "course_name", "lecture", "credits", "max_capacity")
    search_fields = ("course_code", "course_name")


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "enrollment_date")


@admin.register(Assessment)
class AssessmentAdmin(admin.ModelAdmin):
    list_display = ("course", "name", "weight")
    list_filter = ("course",)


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
