from django.urls import path

from .views import admin_views, auth_views, lecturer_views, student_views

urlpatterns = [
    # Sign in, sign out and role-based dashboard redirect
    path("", auth_views.home, name="home"),
    path("login/", auth_views.login_view, name="login"),
    path("logout/", auth_views.logout_view, name="logout"),
    path("dashboard/", auth_views.dashboard_redirect, name="dashboard_redirect"),
    # Student pages
    path("student/dashboard/", student_views.student_dashboard, name="student_dashboard"),
    path("student/performance.json", student_views.student_performance_json, name="student_performance_json"),
    path("student/marks/", student_views.student_marks, name="student_marks"),
    path("student/attendance/", student_views.student_attendance, name="student_attendance"),
    path("student/report/", student_views.student_report, name="student_report"),
    # Lecturer pages
    path("lecturer/roster/", lecturer_views.roster_view, name="lecturer_roster"),
    path("lecturer/assessments/new/", lecturer_views.assessment_create_view, name="lecturer_assessment_create"),
    path("lecturer/marks/", lecturer_views.mark_entry_view, name="lecturer_mark_entry"),
    path("lecturer/conduct/", lecturer_views.conduct_log_view, name="lecturer_conduct"),
    # Admin pages
    path("admin-panel/", admin_views.admin_dashboard, name="admin_dashboard"),
    path("admin-panel/users/create/", admin_views.create_user_view, name="admin_create_user"),
    path("admin-panel/courses/", admin_views.course_list, name="course_list"),
    path("admin-panel/courses/create/", admin_views.create_course_view, name="admin_create_course"),
    path("admin-panel/courses/allocate/", admin_views.allocate_course_view, name="admin_allocate_course"),
    path("admin-panel/courses/<str:course_id>/delete/", admin_views.delete_course_view, name="admin_delete_course"),
]
