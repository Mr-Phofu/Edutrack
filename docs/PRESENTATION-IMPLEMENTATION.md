# EduTrack implementation — Group 4 presentation script

This is the script for talking the group through the app we have now. The code is `EduTrack-Project/studentManagement`. Start it from that folder:

```text
python manage.py seed_demo
python manage.py runserver
```

Open `http://127.0.0.1:8000/login/`.

Demo accounts from `Students/management/commands/seed_demo.py`. Password for all three is `Password123!`. The first sign-in goes to `/password/change/` before any other page.

| Role | User ID |
| --- | --- |
| Admin | `A0010001` |
| Lecturer | `L0010002` |
| Student | `S2104938` |

---

## Part 1 — What we built now

**What it is.** EduTrack is a Django student-information app with three roles: admin, lecturer, and student. People sign in with a User ID, land on a home page for that role, and can change a default password, reset a forgotten one, and sign out. Students see marks, attendance, an academic report, a transcript, module registration, a profile, and their conduct record. Lecturers keep a class roster, add assessments, enter marks one by one or in bulk, take attendance, publish marks, log conduct, export a marksheet, and open course analytics. Admins create and edit users, run the course catalogue, allocate a lecturer or a student to a course, search, read the audit log, archive or restore a user or a course by hand, open an institutional report, export CSV, and export conduct history.

Still not built, in one breath: a 30-minute idle logout, a lock after 3 failed sign-ins, search for the student role, a date range on the summary report, and an automatic archive after 3–5 years. Admin and lecturer search is already in. Do not open the five gaps above as if they were finished. Manual archive at `/admin-panel/archive/` is finished; the automatic age-based job is not.

**Where the files are.** The Django project is `EduTrack-Project/studentManagement`. The app package is `Students/`. Screens live in `edutrack/templates`. Settings are `studentManagement/settings.py`: `AUTH_USER_MODEL = 'Students.User'`, and the database is SQLite at `studentManagement/db.sqlite3`.

**What to say.** Group 4 built EduTrack as a Django site with an admin, a lecturer, and a student. Each person signs in with a User ID: `A0010001`, `L0010002`, or `S2104938`, and the shared demo password is `Password123!`. The first time you sign in, the site sends you to `/password/change/` and you pick a new password before the home page opens. A student then sees marks, attendance, a report, and a transcript. A lecturer can take the register and enter marks. An admin can manage users, courses, the audit log, and a manual archive. We still do not have a 30-minute idle logout, a lock after three failed sign-ins, search for a student, a date range on the report, or an automatic 3-to-5-year archive, so we will leave those out of the demo.

**Show this.** `http://127.0.0.1:8000/login/` after `python manage.py seed_demo`.

---

## Part 2 — Plain HTML files

**What it is.** Before the Django templates, Group 4 kept static HTML you can open in a browser with no server. Two places on disk hold those drafts. `Feature Tracker` has one `plain-html` folder per feature. `FrontEnd Boostrap Prototype` (that spelling is the folder name) holds the earlier landing page, the sign-in page, and a single long preview of the app shell.

**Where the files are.**

- `Feature Tracker/<feature>/plain-html/`
- `FrontEnd Boostrap Prototype/landing/index.html` — landing page
- `FrontEnd Boostrap Prototype/landing/login.html` — sign-in page
- `FrontEnd Boostrap Prototype/preview.html` — one static file that walks the shell; it is not one Django screen

The Feature Tracker files below are the real drafts. Several bulk-mark and attendance files are the same screen with different sample courses.

### Auth and passwords

| HTML file | Screen | Template | View | URL |
| --- | --- | --- | --- | --- |
| `FR01-login-signout/plain-html/login.html` | Sign in | `auth/login.html` | `login_view` | `/login/` |
| `FR01-login-signout/plain-html/login-error.html` | Sign in, error state | `auth/login.html` | `login_view` | `/login/` |
| `FR01-login-signout/plain-html/signout-modal.html` | Sign-out confirmation | shell in `base.html` | `logout_view` | `POST /logout/` |
| `EXTRA-forced-password-change/plain-html/force-password-change.html` | Change password | `auth/force_password_change.html` | `force_password_change` | `/password/change/` |
| `EXTRA-password-reset/plain-html/forgot-password.html` | Forgot password | `auth/forgot_password.html` | `forgot_password` | `/password/forgot/` |
| `EXTRA-password-reset/plain-html/forgot-password-done.html` | Check your e-mail | `auth/forgot_password_done.html` | `password_reset_done` | `/password/forgot/done/` |
| `EXTRA-password-reset/plain-html/reset-password-complete.html` | Password changed | `auth/reset_password_done.html` | `password_reset_complete` | `/password/reset/complete/` |
| `FrontEnd Boostrap Prototype/landing/index.html` | Landing | `auth/landing.html` | `home` | `/` |
| `FrontEnd Boostrap Prototype/landing/login.html` | Sign in (earlier draft) | `auth/login.html` | `login_view` | `/login/` |

### Role homes, accounts, courses

| HTML file | Screen | Template | View | URL |
| --- | --- | --- | --- | --- |
| `FR02-role-based-access/plain-html/admin-dashboard.html` | Admin dashboard | `analytics/dashboard.html` | `admin_dashboard` | `/admin-panel/` |
| `FR15-attendance-performance-analytics/plain-html/admin-analytics.html` | Same admin dashboard | `analytics/dashboard.html` | `admin_dashboard` | `/admin-panel/` |
| `FR02-role-based-access/plain-html/lecturer-dashboard.html` | Class roster | `teachers/list.html` | `roster_view` | `/lecturer/roster/` |
| `FR02-role-based-access/plain-html/student-dashboard.html` | Student dashboard | `analytics/dashboard.html` | `student_dashboard` | `/student/dashboard/` |
| `FR15-attendance-performance-analytics/plain-html/student-dashboard-charts.html` | Same student dashboard | `analytics/dashboard.html` | `student_dashboard` | `/student/dashboard/` |
| `FR04-admin-user-accounts/plain-html/user-list.html` | User accounts | `accounts/user_list.html` | `admin_user_list` | `/admin-panel/users/` |
| `FR04-admin-user-accounts/plain-html/create-user.html` | Create user | `students/registration.html` | `create_user` | `/admin-panel/users/create/` |
| `FR06-add-domain-records/plain-html/add-student.html` | Same create-user screen | `students/registration.html` | `create_user` | `/admin-panel/users/create/` |
| `FR04-admin-user-accounts/plain-html/user-edit.html` | Edit user | `accounts/user_edit.html` | `admin_edit_user` | `/admin-panel/users/<user id>/edit/` |
| `EXTRA-course-catalog/plain-html/course-catalog.html` | Academics | `courses/catalog.html` | `course_list` | `/admin-panel/courses/` |
| `FR07-edit-domain-records/plain-html/edit-course.html` | Edit course | `courses/edit.html` | `edit_course_view` | `/admin-panel/courses/<code>/edit/` |
| `EXTRA-course-allocation/plain-html/allocate-course.html` | Allocate course | `teachers/assign_course.html` | `allocate_course_view` | `/admin-panel/courses/allocate/` |
| `FR08-delete-with-confirmation/plain-html/course-delete-confirm.html` | Delete course confirm | `courses/catalog.html` | `delete_course_view` | `/admin-panel/courses/?confirm_delete=<code>` |

### Students, grades, attendance

| HTML file | Screen | Template | View | URL |
| --- | --- | --- | --- | --- |
| `FR07-edit-domain-records/plain-html/edit-student.html` | Edit student | `students/edit_student.html` | `admin_edit_student` | `/admin-panel/students/<student number>/edit/` |
| `FR08-delete-with-confirmation/plain-html/delete-student-confirm.html` | Delete student confirm | `students/edit_student.html` | `admin_delete_student` | same edit URL with `confirm_delete` |
| `FR07-edit-domain-records/plain-html/student-profile.html` | My profile | `students/profile.html` | `student_profile` | `/student/profile/` |
| `EXTRA-module-registration/plain-html/module-registration.html` | Module registration | `courses/module_registration.html` | `module_registration` | `/student/modules/` |
| `FR10-student-marks-transcripts/plain-html/student-marks.html` | My grades | `grades/performance.html` | `student_grades` | `/student/marks/` |
| `FR07-edit-domain-records/plain-html/mark-entry.html` | Assessments and marks | `grades/entry_grid.html` | `mark_entry_view` | `/lecturer/marks/` |
| `FR07-edit-domain-records/plain-html/bulk-mark-entry-cmpg111-test-1.html` | Bulk mark entry | `grades/bulk_mark_entry.html` | `bulk_mark_entry` | `/lecturer/courses/<code>/assessments/<id>/marks/` |
| `FR07-edit-domain-records/plain-html/bulk-mark-entry-cmpg111-assignment-1.html` | Same screen, another assessment | `grades/bulk_mark_entry.html` | `bulk_mark_entry` | same pattern |
| `FR07-edit-domain-records/plain-html/bulk-mark-entry-cmpg111-final-exam.html` | Same screen | `grades/bulk_mark_entry.html` | `bulk_mark_entry` | same pattern |
| `FR07-edit-domain-records/plain-html/bulk-mark-entry-cmpg221-quiz.html` | Same screen | `grades/bulk_mark_entry.html` | `bulk_mark_entry` | same pattern |
| `FR07-edit-domain-records/plain-html/bulk-mark-entry-cmpg221-project.html` | Same screen | `grades/bulk_mark_entry.html` | `bulk_mark_entry` | same pattern |
| `FR07-edit-domain-records/plain-html/bulk-mark-entry-cmpg221-exam.html` | Same screen | `grades/bulk_mark_entry.html` | `bulk_mark_entry` | same pattern |
| `FR07-edit-domain-records/plain-html/bulk-mark-entry-errors.html` | Bulk mark entry with errors | `grades/bulk_mark_entry.html` | `bulk_mark_entry` | same pattern |
| `FR08-delete-with-confirmation/plain-html/delete-assessment-confirm.html` | Delete assessment confirm | `grades/entry_grid.html` | `lecturer_delete_assessment` | `/lecturer/marks/?confirm_delete=<id>` |
| `EXTRA-publish-marks/plain-html/publish-marks.html` | Publish marks | `grades/publish.html` | `lecturer_publish_marks` | `/lecturer/publish/` |
| `EXTRA-attendance-register/plain-html/attendance-register-cmpg111.html` | Mark attendance | `attendance/mark_register.html` | `mark_attendance` | `/lecturer/courses/<code>/attendance/` |
| `EXTRA-attendance-register/plain-html/attendance-register-cmpg221.html` | Same screen, other course | `attendance/mark_register.html` | `mark_attendance` | same pattern |
| `FR15-attendance-performance-analytics/plain-html/student-attendance.html` | Student attendance | `attendance/history.html` | `attendance_list` | `/student/attendance/` |

### Search, reports, archive, conduct

| HTML file | Screen | Template | View | URL |
| --- | --- | --- | --- | --- |
| `FR09-search-with-filters/plain-html/roster.html` | Class roster | `teachers/list.html` | `roster_view` | `/lecturer/roster/` |
| `FR09-search-with-filters/plain-html/roster-search-results.html` | Roster with a search | `teachers/list.html` | `roster_view` | `/lecturer/roster/?q=` |
| `FR09-search-with-filters/plain-html/system-search.html` | Search records | `search/system_search.html` | `admin_search` | `/admin-panel/search/` |
| `FR05-audit-log/plain-html/audit-log.html` | Audit log | `audit/log.html` | `admin_audit_log` | `/admin-panel/audit-log/` |
| `FR11-data-retention-archiving/plain-html/archive-management.html` | Data archive | `admin/archive.html` | `admin_archive` | `/admin-panel/archive/` |
| `FR12-summary-reports/plain-html/institutional-report.html` | Institutional report | `reports/institutional.html` | `admin_reports` | `/admin-panel/reports/` |
| `FR14-pdf-export/plain-html/admin-report-pdf.html` | Same report, print layout | `reports/institutional.html` | `admin_reports` | `/admin-panel/reports/` |
| `FR12-summary-reports/plain-html/student-report.html` | Academic report | `reports/student_report.html` | `student_report` | `/student/report/` |
| `FR14-pdf-export/plain-html/student-report-pdf.html` | Same report, print layout | `reports/student_report.html` | `student_report` | `/student/report/` |
| `FR10-student-marks-transcripts/plain-html/student-transcript.html` | Academic transcript | `reports/academic_transcript.html` | `academic_transcript` | `/student/transcript/` |
| `FR13-csv-export/plain-html/admin-csv-export.html` | Export CSV | `reports/export_csv.html` | `admin_export_csv` | `/admin-panel/export/csv/` |
| `FR13-csv-export/plain-html/marksheet-export.html` | Marksheet CSV | no page template; the view returns a file | `export_marksheet_csv` | `/lecturer/courses/<code>/marksheet.csv` |
| `FR15-attendance-performance-analytics/plain-html/lecturer-analytics.html` | Course analytics | `analytics/lecturer.html` | `lecturer_analytics` | `/lecturer/analytics/` |
| `EXTRA-conduct-log/plain-html/conduct-log.html` | Conduct log | `disciplinary/incident_form.html` | `conduct_log_view` | `/lecturer/conduct/` |
| `FR16-export-disciplinary-history/plain-html/disciplinary-history.html` | Disciplinary history | `disciplinary/history.html` | `admin_conduct_history` | `/admin-panel/conduct/` |
| `FR16-export-disciplinary-history/plain-html/my-conduct-record.html` | My conduct record | `disciplinary/history.html` | `student_conduct_record` | `/student/conduct/` |

`FR15-attendance-performance-analytics/plain-html/student-performance-sample.json` is sample chart data, not a screen.

**What to say.** The plain HTML sits in Feature Tracker, with one `plain-html` folder for each feature, and in FrontEnd Boostrap Prototype for the landing page and sign-in. You can double-click those files and the browser draws them with no Django running. The Feature Tracker copies are saved pictures of the screens, filled with sample names. The prototype landing and login are the earlier static versions of `/` and `/login/`. When we show a screen, we open the HTML file first, then the same URL in the running app, so you can see the draft and the live page side by side. `preview.html` in the prototype folder is one long static shell, so we treat it as a sketch, not as a single route.

**Show this.** `Feature Tracker/FR01-login-signout/plain-html/login.html` next to `http://127.0.0.1:8000/login/`.

---

## Part 3 — Templates

**What it is.** The live pages are Django templates. `settings.py` loads them from `edutrack/templates`. A template is the HTML draft with Django tags, so one file serves every user. `base.html` is the shell. `components/` holds the nav and the page links.

**Where the files are.** `EduTrack-Project/studentManagement/edutrack/templates/`.

| Folder | Screens |
| --- | --- |
| `auth/` | `landing.html`, `login.html`, `force_password_change.html`, `forgot_password.html`, `forgot_password_done.html`, `reset_password.html`, `reset_password_done.html`, plus `password_reset_email.txt` and `password_reset_subject.txt` |
| `accounts/` | `user_list.html`, `user_edit.html` |
| `students/` | `registration.html` (create user), `edit_student.html`, `profile.html` |
| `courses/` | `catalog.html`, `edit.html`, `module_registration.html` |
| `teachers/` | `list.html` (roster), `assign_course.html` |
| `grades/` | `performance.html`, `entry_grid.html`, `bulk_mark_entry.html`, `publish.html` |
| `attendance/` | `history.html`, `mark_register.html` |
| `reports/` | `student_report.html`, `academic_transcript.html`, `institutional.html`, `export_csv.html` |
| `analytics/` | `dashboard.html` (admin and student homes), `lecturer.html` |
| `search/` | `system_search.html` |
| `audit/` | `log.html` |
| `admin/` | `archive.html` |
| `disciplinary/` | `incident_form.html`, `history.html` |
| `components/` | `_nav_links.html`, `_pagination.html` |

`403.html` and `403_csrf.html` sit next to `base.html`. Django uses them when a role is blocked or a form token fails.

**What to say.** The HTML drafts became the files under `edutrack/templates`. Django fills those files when a view runs, which is why the live page shows the signed-in person and the demo courses instead of the sample names in the HTML file. We grouped them the way the site is grouped: auth, accounts, courses, grades, attendance, reports, and the admin tools. `base.html` is the frame around every signed-in page, and the nav partial decides which links each role sees. The admin dashboard and the student dashboard share `analytics/dashboard.html`; the view passes different data. The conduct history page is one template used by both the admin list and the student record.

**Show this.** `edutrack/templates/auth/login.html` and `edutrack/templates/base.html`.

---

## Part 4 — Views

**What it is.** A view is the Python function that checks the role, reads or saves the database, and picks a template. They live in the `Students/views/` package. `views/__init__.py` re-exports the public functions so `Students/urls.py` can import them from one place.

**Where the files are.** `EduTrack-Project/studentManagement/Students/views/`.

**What to say.** Each screen you click is a function in `Students/views`. The package is split by job: sign-in, the admin home and courses, user admin, the student pages, the lecturer pages, then search, analytics, reports, conduct, CSV export, the audit log, and archive. `urls.py` points a path at one of those functions. If a lecturer opens a student-only URL, the decorator sends them away. When we open a file in this folder, the function name is what the URL calls, and the `render` line is the template from Part 3.

**Show this.** `Students/views/` in the editor, starting with `auth_views.py`.

### `auth_views.py`

Sign-in, sign-out, the role redirect, and the public password reset.

| Function | URL |
| --- | --- |
| `home` | `/` |
| `login_view` | `/login/` |
| `logout_view` | `POST /logout/` |
| `dashboard_redirect` | `/dashboard/` |
| `forgot_password` | `/password/forgot/` |
| `password_reset_done` | `/password/forgot/done/` |
| `password_reset_confirm` | `/password/reset/<uidb64>/<token>/` |
| `password_reset_complete` | `/password/reset/complete/` |

After a good sign-in, `dashboard_redirect` sends an admin to `/admin-panel/`, a lecturer to `/lecturer/roster/`, and a student to `/student/dashboard/`.

### `admin_views.py`

The admin home, create-user, the forced password page, and the course catalogue.

| Function | URL |
| --- | --- |
| `admin_dashboard` | `/admin-panel/` |
| `create_user` | `/admin-panel/users/create/` |
| `force_password_change` | `/password/change/` |
| `course_list` | `/admin-panel/courses/` |
| `create_course_view` | `/admin-panel/courses/create/` |
| `edit_course_view` | `/admin-panel/courses/<course id>/edit/` |
| `allocate_course_view` | `/admin-panel/courses/allocate/` |
| `delete_course_view` | `/admin-panel/courses/<course id>/delete/` |

`force_password_change` is for every role, not only admins. The middleware sends anyone who still has `Password123!` there.

### `user_admin_views.py`

The user list and the edit, activate, delete, and reset actions.

| Function | URL |
| --- | --- |
| `admin_user_list` | `/admin-panel/users/` |
| `admin_edit_user` | `/admin-panel/users/<user id>/edit/` |
| `admin_toggle_active` | `/admin-panel/users/<user id>/active/` |
| `admin_delete_user` | `/admin-panel/users/<user id>/delete/` |
| `admin_reset_password` | `/admin-panel/users/<user id>/reset-password/` |
| `admin_edit_student` | `/admin-panel/students/<student number>/edit/` |
| `admin_delete_student` | `/admin-panel/students/<student number>/delete/` |

### `student_views.py`

The signed-in student.

| Function | URL |
| --- | --- |
| `student_dashboard` | `/student/dashboard/` |
| `student_performance_json` | `/student/performance.json` |
| `student_grades` | `/student/marks/` |
| `attendance_list` | `/student/attendance/` |
| `student_report` | `/student/report/` |
| `academic_transcript` | `/student/transcript/` |
| `module_registration` | `/student/modules/` |
| `student_profile` | `/student/profile/` |

### `lecturer_views.py`

Roster, assessments, marks, attendance, the marksheet download, conduct, and publish.

| Function | URL |
| --- | --- |
| `roster_view` | `/lecturer/roster/` |
| `assessment_create_view` | `/lecturer/assessments/new/` |
| `lecturer_delete_assessment` | `/lecturer/assessments/<id>/delete/` |
| `mark_entry_view` | `/lecturer/marks/` |
| `bulk_mark_entry` | `/lecturer/courses/<course id>/assessments/<id>/marks/` |
| `mark_attendance` | `/lecturer/courses/<course id>/attendance/` |
| `export_marksheet_csv` | `/lecturer/courses/<course id>/marksheet.csv` |
| `conduct_log_view` | `/lecturer/conduct/` |
| `lecturer_publish_marks` | `/lecturer/publish/` |

### `search_views.py`

`admin_search` serves both `/admin-panel/search/` and `/lecturer/search/`. A lecturer only sees their own courses. A student cannot open either URL.

### `analytics_views.py`

`lecturer_analytics` serves `/lecturer/analytics/`. The admin and student chart homes are `admin_dashboard` and `student_dashboard`, which both render `analytics/dashboard.html`.

### `report_views.py`

`admin_reports` serves `/admin-panel/reports/`. Filters on that page are department and course. There is no from/to date.

### `conduct_views.py`

| Function | URL |
| --- | --- |
| `admin_conduct_history` | `/admin-panel/conduct/` |
| `admin_conduct_export` | `/admin-panel/conduct/export.csv` |
| `student_conduct_record` | `/student/conduct/` |

### `export_views.py`

`admin_export_csv` serves `/admin-panel/export/csv/`. With no `dataset` query it shows the page. With `dataset` set to users, enrolments, attendance, or marks, it returns the CSV.

### `audit_views.py`

`admin_audit_log` serves `/admin-panel/audit-log/`.

### `archive_views.py`

| Function | URL |
| --- | --- |
| `admin_archive` | `/admin-panel/archive/` |
| `admin_archive_user` | `/admin-panel/users/<user id>/archive/` |
| `admin_archive_course` | `/admin-panel/courses/<course id>/archive/` |

This is the manual flag. It does not archive a row because it is 3–5 years old.

---

## Part 5 — Models

**What it is.** `Students/models.py` is the database shape. `User` extends Django’s user. The login name is the User ID: `A`, `L`, or `S`, then 7 digits. That value is `username`. A `user_id` property returns the same string. It is not a separate integer column.

**Where the files are.** `Students/models.py`. The table is created in SQLite (`studentManagement/db.sqlite3`). `AUTH_USER_MODEL = 'Students.User'` in `studentManagement/settings.py`.

**Classes and the SDD fields we kept.**

| Class | What it stores | Field to point at |
| --- | --- | --- |
| `User` | Role (`admin`, `lecturer`, `student`), `username` as the User ID, `is_archived`, `archived_at` | `username` |
| `Admin` | Admin profile. Primary key `employee_id` (`A` + 7 digits). `office_number` | `employee_id` |
| `Lecture` | Lecturer profile. The class name in code is `Lecture`. Primary key `employee_id` (`L` + 7 digits). `department` | `employee_id` |
| `Student` | Student profile. Primary key `student_number` (`S` + 7 digits). Phone, date of birth, `enrollment_status` | `student_number` |
| `Course` | `course_code`, name, credits, capacity, lecturer, archive flag | `course_code` |
| `Enrollment` | Student in a course | `enrollment_date` |
| `Assessment` | One test, assignment, or exam, with a weight out of 100, and a published flag | `weight` |
| `AssessmentMark` | One student’s result for one assessment | `score` |
| `Attendance` | One class session | `class_date`, `status` (`P`, `L`, `A`, `E`) |
| `DisciplinaryHistory` | One conduct entry, points and a description | `incident_date` |
| `AuditLog` | Who did what, append-only | `action`, `timestamp` |

**What to say.** Open `Students/models.py` and start at `User`. The User ID is the username: `A`, `L`, or `S`, plus 7 digits, for example `A0010001`. It is not an integer `user_id`. Admins and lecturers keep that same ID on `employee_id`, and the lecturer class is called `Lecture` in the file. A student keeps it on `student_number`. A mark is the field `score` on `AssessmentMark`, a percentage out of 100. An enrolment stores `enrollment_date`. Attendance stores `class_date` and `status`. A conduct row stores `incident_date`. The database is the SQLite file next to the project, and Django is told to use `Students.User` as the account model.

**Show this.** `Students/models.py` at `class AssessmentMark` (`score`) and `class Enrollment` (`enrollment_date`).

---

## Part 6 — URLs

**What it is.** `studentManagement/urls.py` is the front door. It mounts Django’s own admin at `/admin/` and includes `Students/urls.py` at the site root, so every path in the app file is a path on the site.

**Where the files are.**

- `studentManagement/urls.py` — `path('admin/', admin.site.urls)` and `path('', include('Students.urls'))`
- `Students/urls.py` — the app paths

**Groups in `Students/urls.py`.**

Auth: `/`, `/login/`, `/logout/`, `/dashboard/`, `/password/change/`, `/password/forgot/`, `/password/forgot/done/`, `/password/reset/<uidb64>/<token>/`, `/password/reset/complete/`.

Student: `/student/dashboard/`, `/student/performance.json`, `/student/marks/`, `/student/attendance/`, `/student/report/`, `/student/transcript/`, `/student/modules/`, `/student/profile/`, `/student/conduct/`.

Lecturer: `/lecturer/roster/`, `/lecturer/assessments/new/`, `/lecturer/assessments/<id>/delete/`, `/lecturer/marks/`, `/lecturer/courses/<course>/assessments/<id>/marks/`, `/lecturer/courses/<course>/attendance/`, `/lecturer/courses/<course>/marksheet.csv`, `/lecturer/conduct/`, `/lecturer/search/`, `/lecturer/analytics/`, `/lecturer/publish/`.

Admin: `/admin-panel/` and everything under it — users, search, audit log, archive, reports, conduct, CSV export, and courses.

The demo admin is also a Django superuser, so `A0010001` can open `/admin/` after the password change. That is Django’s admin site, separate from `/admin-panel/`.

**What to say.** `studentManagement/urls.py` is only a few lines. It sends `/admin/` to Django’s built-in admin, and it includes `Students/urls.py` for the rest of the site. Inside `Students/urls.py` the paths are grouped: auth at the top, then `/student/`, then `/lecturer/`, then `/admin-panel/`. The name on each path is what a template uses when it builds a link, so if a button breaks we look here for the name and the function. A student URL will not serve a lecturer page, because the view checks the role before it renders.

**Show this.** `studentManagement/urls.py`, then the four comment blocks in `Students/urls.py`.

---

## Part 7 — Forms

**What it is.** `Students/forms.py` checks the input before a view saves it. `BootstrapFormMixin` puts the Bootstrap class on each field. There is no separate delete form: delete actions post a confirmation from the page.

**Where the files are.** `Students/forms.py`.

| Form | View | URL |
| --- | --- | --- |
| `LoginForm` | `login_view` | `/login/` |
| `ForgotPasswordForm` | `forgot_password` | `/password/forgot/` |
| `ResetPasswordForm` | `password_reset_confirm` | `/password/reset/<uidb64>/<token>/` |
| `ForcePasswordChangeForm` | `force_password_change` | `/password/change/` |
| `CreateUserForm` | `create_user` | `/admin-panel/users/create/` |
| `EditUserForm` | `admin_edit_user` | `/admin-panel/users/<user id>/edit/` |
| `EditStudentForm` | `admin_edit_student` | `/admin-panel/students/<student number>/edit/` |
| `CourseForm` | `course_list`, `create_course_view` | `/admin-panel/courses/` and `/admin-panel/courses/create/` |
| `EditCourseForm` | `edit_course_view` | `/admin-panel/courses/<course id>/edit/` |
| `AllocateCourseForm` | `allocate_course_view` | `/admin-panel/courses/allocate/` |
| `StudentProfileForm` | `student_profile` | `/student/profile/` |
| `AssessmentForm` | `assessment_create_view` (also shown on the mark page) | `/lecturer/assessments/new/` |
| `MarkEntryForm` | `mark_entry_view` | `/lecturer/marks/` |
| `BulkMarkEntryForm` | `bulk_mark_entry` | `/lecturer/courses/<course>/assessments/<id>/marks/` |
| `AttendanceRegisterForm` | `mark_attendance` | `/lecturer/courses/<course>/attendance/` |
| `ConductLogForm` | `conduct_log_view` | `/lecturer/conduct/` |
| `SearchForm` | `admin_search` | `/admin-panel/search/` and `/lecturer/search/` |
| `AuditLogFilterForm` | `admin_audit_log` | `/admin-panel/audit-log/` |
| `ConductFilterForm` | `admin_conduct_history`, `admin_conduct_export` | `/admin-panel/conduct/` |

**What to say.** Forms live in `Students/forms.py`. The sign-in page uses `LoginForm`, which only accepts an ID shaped like `S` or `A` or `L` plus 7 digits. Creating a person uses `CreateUserForm`. If the admin leaves the password blank, the account gets `Password123!` and the person must change it. Lecturers post marks through `MarkEntryForm` or `BulkMarkEntryForm`, and the register is `AttendanceRegisterForm`. Search, the audit log, and the conduct list use filter forms on the query string. The view named in the table is the one that builds the form and, when it is valid, writes the row.

**Show this.** `Students/forms.py` at `class LoginForm` and `class MarkEntryForm` (the mark field on the form is `score`).

---

## Part 8 — Utils

**What it is.** `Students/utils.py` holds the shared rules: how an ID is built, how a percentage becomes a level or a distinction, and how attendance is counted. Marks in this file are percentages. There is no GPA and there are no A–F letters.

**Where the files are.** `Students/utils.py`.

**ID generation.** Patterns are `S` + 7 digits, `A` + 7 digits, and `L` + 7 digits, matched in full (`S2104938`, `A0010001`, `L0010002`). `generate_student_number` and `generate_staff_id` build a random 7-digit tail and skip any ID already stored. `generate_user_id_for_role` picks student, admin, or lecturer. The default password constant in this file is `Password123!`.

**Marks and distinction.** `DISTINCTION_MIN` is 75. `is_distinction`, `mark_outcome`, and `overall_standing` use 75, and the transcript prints that standing (`Distinction / Cum Laude` from 75). `REPORT_DISTINCTION_MIN` is 80. The academic report badge uses 80, which is achievement level 7. Pass is 50. A supplementary band is 40–49. Below 40 is a fail. `weighted_average` skips assessments that have no mark yet and rescales the weights that do have marks. `course_mark_summary` collects one student’s scores for one course.

**Attendance percentage.** `attendance_percentage` is (present + late) / (present + late + absent), as a percentage. Excused sessions are left out of both the top and the bottom. `ATTENDANCE_SUB_MINIMUM` is 80. `attendance_summary` reports the counts, the percentage, and whether the student meets that 80.

The same file also has conduct helpers (start at 100, clamp between 0 and 100). The talk above is the ID, mark, and attendance code that is actually in `utils.py`.

**What to say.** `utils.py` is where the ID rule lives: `A`, `L`, or `S`, then exactly 7 digits, and the generator will not hand out an ID that is already taken. Marks are percentages. On the transcript, distinction starts at 75 percent, and that is the constant `DISTINCTION_MIN`. On the academic report, the distinction badge starts at 80 percent, and that is `REPORT_DISTINCTION_MIN`. Attendance percentage counts present and late over present, late, and absent, and an excused class is left out. The attendance sub-minimum in this file is 80 percent. If someone asks where a rule is calculated, this is the file, and the views call it rather than redoing the sum.

**Show this.** `Students/utils.py` at `STUDENT_ID_PATTERN` and at `DISTINCTION_MIN` / `REPORT_DISTINCTION_MIN`.

---

## Part 9 — Tests

**What it is.** Automated tests for the app. They live in `Students/tests/`. `helpers.py` builds signed-in admin, lecturer, and student accounts for the other files. It is not a feature test by itself.

**Where the files are.** `EduTrack-Project/studentManagement/Students/tests/`.

Run them from the `studentManagement` folder:

```text
python manage.py test Students
```

| File | What it covers |
| --- | --- |
| `test_core.py` | ID shape, achievement levels, weighted average, attendance, conduct score, who may open which home, role redirects, `seed_demo`, and that the real templates render |
| `test_admin_portal.py` | ID rules and the create-user view |
| `test_user_management.py` | User list, edit, deactivate, delete, and admin password reset |
| `test_password_change.py` | Forced password change and the middleware that sends people to `/password/change/` |
| `test_password_reset.py` | Forgot-password and the token reset |
| `test_student_portal.py` | Academic transcript and module registration |
| `test_lecturer_portal.py` | Bulk mark entry, the attendance register, and the CSV marksheet |
| `test_publish_marks.py` | Publishing and unpublishing marks, and that students only see published work |
| `test_domain_records.py` | Admin edits of a student and a course, and the student profile page |
| `test_delete_records.py` | Delete student and delete assessment, with the confirmation step |
| `test_search.py` | Admin and lecturer search with filters; a lecturer only sees their courses |
| `test_audit.py` | Audit rows are written, and the admin log can be filtered |
| `test_archive.py` | Manual archive and restore; an archived account cannot sign in |
| `test_analytics.py` | Lecturer analytics and the admin dashboard figures |
| `test_institutional_report.py` | The admin institutional report |
| `test_admin_exports.py` | Admin CSV exports |
| `test_conduct_history.py` | Disciplinary history list and its CSV |
| `test_seed_bulk.py` | The bulk seed command and a search over that data |

**What to say.** The tests are in `Students/tests`, one file per area, and `helpers.py` only builds the accounts the others log in as. `test_core.py` covers the ID rule, the mark bands, attendance, and whether each role lands on the right home. The portal files cover the student transcript, the lecturer register and bulk marks, and the admin user screens. Search, audit, archive, reports, exports, and conduct each have their own file. From the `studentManagement` folder we run `python manage.py test Students`. A failure names the file and the test, so we open that file rather than reading every assertion in the talk.

**Show this.** The folder `Students/tests/`, then run `python manage.py test Students` if there is time.

---

## Part 10 — Seed commands

**What it is.** Two management commands fill the database. Run both from `EduTrack-Project/studentManagement`.

**Where the files are.**

- `Students/management/commands/seed_demo.py`
- `Students/management/commands/seed_bulk.py`

**`seed_demo`.** Creates or updates three accounts and two courses. Password for every demo account is `Password123!`. Because that is the default password, the first sign-in goes to `/password/change/`.

```text
python manage.py seed_demo
python manage.py seed_demo --reset
```

`--reset` deletes the demo courses `DEMO111` and `DEMO121` and the three demo users, then creates them again. Every run also deletes old demo usernames if they are still in the database: `421049381`, `42104938`, `20010001`, `30010002`.

| Role | User ID | Name | Courses |
| --- | --- | --- | --- |
| Admin | `A0010001` | Demo Admin | Django admin as well (`is_staff`, `is_superuser`) |
| Lecturer | `L0010002` | Demo Lecturer | Teaches `DEMO111` and `DEMO121` |
| Student | `S2104938` | Demo Student | Enrolled in both |

`DEMO111` is Introduction to Web Development (Test 1 at 68, Assignment 1 at 82, Final Exam not marked yet). `DEMO121` is Databases Fundamentals (Quiz 45, Project 52) and its attendance pattern sits under the 80 percent sub-minimum. Two conduct entries are stored for the demo student (−10 and −15).

**`seed_bulk`.** Builds a large set for search checks. It does not use `Password123!`, so these accounts are not sent to the forced password page.

```text
python manage.py seed_bulk
python manage.py seed_bulk --clear
```

Password: `BulkSeed#2026`. First name on every generated user: `BulkSeed`.

| Records | IDs |
| --- | --- |
| 500 students | `S8000000`–`S8000499` |
| 10 lecturers | `L8000000`–`L8000009` |
| 20 courses | `BLK101`–`BLK120` |

Each student is enrolled in 3 of those courses, with a Test 1 (weight 40) and an Exam (weight 60), scores between 35 and 95, and three attendance rows. `--clear` deletes only `BLK*` courses and users whose first name is `BulkSeed`.

**What to say.** If the database is empty, we run `python manage.py seed_demo` inside `studentManagement`. That writes admin `A0010001`, lecturer `L0010002`, and student `S2104938`, all with password `Password123!`, plus courses `DEMO111` and `DEMO121`. The first login for those three opens `/password/change/`. `python manage.py seed_demo --reset` wipes those demo rows and writes them again, and it also removes the old numeric demo IDs if they are still there. `python manage.py seed_bulk` is the big set: 500 students from `S8000000` to `S8000499`, 10 lecturers from `L8000000` to `L8000009`, and courses `BLK101` to `BLK120`, with password `BulkSeed#2026`. `--clear` removes only that bulk set.

**Show this.** `Students/management/commands/seed_demo.py` at `ADMIN_ID`, `LECTURER_ID`, `STUDENT_ID`, and `DEMO_PASSWORD`.

---

## If we only have about five minutes

Open these parts in this order. Leave the rest for questions.

1. **Part 1.** Browser on `http://127.0.0.1:8000/login/`. Sign in as `S2104938` with `Password123!`, set a new password on `/password/change/`, and show the student dashboard. Say the five gaps in one sentence and do not click them.
2. **Part 3.** Open `edutrack/templates/auth/login.html` beside the live sign-in page.
3. **Part 5.** Open `Students/models.py` and point at `score`, `enrollment_date`, and the User ID on `username`.
4. **Part 6.** Open `Students/urls.py` and show the auth, student, lecturer, and admin groups.
5. Stop. If the login fails because the database is empty, run the `seed_demo` command from Part 10 first, then go back to step 1.
