from .admin_views import (
    admin_dashboard,
    allocate_course_view,
    course_list,
    create_course_view,
    create_user,
    delete_course_view,
    edit_course_view,
    force_password_change,
)
from .auth_views import (
    dashboard_redirect,
    forgot_password,
    home,
    login_view,
    logout_view,
    password_reset_complete,
    password_reset_confirm,
    password_reset_done,
)
from .analytics_views import lecturer_analytics
from .archive_views import admin_archive, admin_archive_course, admin_archive_user
from .audit_views import admin_audit_log
from .conduct_views import admin_conduct_export, admin_conduct_history, student_conduct_record
from .export_views import admin_export_csv
from .report_views import admin_reports
from .search_views import admin_search
from .lecturer_views import (
    assessment_create_view,
    bulk_mark_entry,
    conduct_log_view,
    export_marksheet_csv,
    lecturer_delete_assessment,
    lecturer_publish_marks,
    mark_attendance,
    mark_entry_view,
    roster_view,
)
from .student_views import (
    academic_transcript,
    module_registration,
    student_attendance,
    student_dashboard,
    student_marks,
    student_performance_json,
    student_profile,
    student_report,
)
from .user_admin_views import (
    admin_delete_student,
    admin_delete_user,
    admin_edit_student,
    admin_edit_user,
    admin_reset_password,
    admin_toggle_active,
    admin_user_list,
)
