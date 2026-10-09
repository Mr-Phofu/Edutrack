from .admin_views import (
    admin_dashboard,
    allocate_course_view,
    course_list,
    create_course_view,
    create_user_view,
    delete_course_view,
)
from .auth_views import dashboard_redirect, home, login_view, logout_view
from .lecturer_views import assessment_create_view, conduct_log_view, mark_entry_view, roster_view
from .student_views import (
    student_attendance,
    student_dashboard,
    student_marks,
    student_performance_json,
    student_report,
)
