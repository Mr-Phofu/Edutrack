# Group 4 — SWE_G4 build steps

Work in this order, on your own machine, with your own git name and email. One pull request at a time. Merge into `main` with a merge commit. Do not squash.

Remote: `https://github.com/Group-four-SWE/SWE_G4.git`

Copy files from the local finished tree into your SWE_G4 clone. Do not `git push` that finished tree, and do not add it as a git remote.

```text
SOURCE = C:\Users\Excalibur\Desktop\CMPG FINAL WEB PROJECT\EduTrack-Project\studentManagement
DEST   = the studentManagement folder inside your SWE_G4 clone
```

The finished app uses `Students.User`, a `views/` package, and migrations `0001`–`0008`. The repo on GitHub still uses `django.contrib.auth.models.User`, one `Students/views.py`, and migrations `0001` and `0002`. Replace those files. Do not edit the old models in place. Do not run `django-admin startproject`. Do not keep the old migration files next to the new ones.

Manual checks follow `EduTrack-Project\docs\CMPG224 Test Cases EduTrack.docx`.

## Rules for every commit

1. Set your identity inside the SWE_G4 clone (this does not change anyone else's laptop):

```powershell
git config user.name "Your Full Name"
git config user.email "YOUR-GITHUB-EMAIL"
git config user.name
git config user.email
```

The email is the one on your GitHub account. Read the two lines back before you commit. If the name is not yours, stop.

2. Branch from an up-to-date `main`. Do not commit on `main`. Do not `git push origin main`.

```powershell
git checkout main
git pull origin main
git checkout -b your-branch-name
```

3. Copy only the files in your section. Skip `db.sqlite3`, `__pycache__`, `*.pyc`, `venv`, `.venv`, and `.env`. If a file is already on `main` from an earlier person, leave it.

4. `Students/urls.py` grows by edit. Import each view from its module (`from .views.auth_views import login_view`). Do not paste the finished `urls.py` while later modules are missing. `from .views import auth_views` loads `views/__init__.py` first, and the finished `__init__.py` imports every view module.

5. `Students/views/__init__.py` stays empty until Kyere's last view commit. He is the only person who copies the finished `__init__.py`, and only after every view module is in the tree.

6. Open the pull request after both of your commits are pushed. Base branch: `main`. On GitHub choose **Create a merge commit**. Leave Squash and merge unused for these five pull requests.

7. Commit messages describe files that are in that commit. Do not write a commit for a feature the app does not have:

- 30-minute idle logout
- lockout after 3 failed sign-ins
- student system search (admin and lecturer search is a later commit)
- a report filtered by a from/to date
- automatic archive after 3–5 years (the archive page is a manual flag)

## After you pull main

From `studentManagement`, with the virtual environment on and `DATABASE_URL` set to the same database the group is using:

```powershell
cd studentManagement
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
```

Demo accounts from `seed_demo` (password `Password123!`):

| Role | User ID | After a full build, lands on |
|---|---|---|
| Admin | `20010001` | `/admin-panel/` |
| Lecturer | `30010002` | `/lecturer/roster/` |
| Student | `42104938` | `/student/dashboard/` |

The first sign-in with `Password123!` is sent to `/password/change/` once that route exists. Until then, open the login page with a browser GET and do not submit the demo password.

PostgreSQL setup is in Phelokazi's section. Everyone else only migrates the database that is already there.

---

## 1. Phelokazi Ntaka — foundation

Branch: `phelokazi/foundation`

You make `migrate` work on a new PostgreSQL database. `/` may 404. That is expected. Do not copy view modules or templates.

### Identity, clone, branch

```powershell
git clone https://github.com/Group-four-SWE/SWE_G4.git
cd SWE_G4
git config user.name "Phelokazi Ntaka"
git config user.email "YOUR-GITHUB-EMAIL"
git checkout main
git pull origin main
git checkout -b phelokazi/foundation
```

### Delete these files in DEST

The old `0002` has a different name from the new `0002`. If both exist, Django will try to apply both histories.

- `Students\views.py` (a `views` folder cannot sit beside `views.py`)
- `Students\tests.py`
- `Students\migrations\0001_initial.py`
- `Students\migrations\0002_alter_admin_employee_id_alter_lecture_employee_id.py`
- `db.sqlite3` if it is there

Keep `Students\migrations\__init__.py`.

### Copy these files

From `SOURCE` to the same relative path under `DEST`:

- `Students\models.py`
- `Students\utils.py`
- `Students\apps.py`
- `Students\admin.py`
- `Students\forms.py` (one file; later views import `LoginForm`, `CreateUserForm`, and the rest from it)
- `Students\decorators.py`
- `Students\viewhelpers.py`
- `Students\audit.py` (`apps.py` calls it on startup; `audit.py` imports `viewhelpers`)
- `Students\context_processors.py`
- `Students\middleware.py`
- `Students\management\__init__.py`
- `Students\management\commands\__init__.py`
- `Students\management\commands\seed_demo.py`
- `Students\migrations\0001_initial.py`
- `Students\migrations\0002_search_indexes.py`
- `Students\migrations\0003_audit_log.py`
- `Students\migrations\0004_student_profile_fields.py`
- `Students\migrations\0005_assessment_published.py`
- `Students\migrations\0006_archive_flags.py`
- `Students\migrations\0007_auditlog_assessment_delete.py`
- `Students\migrations\0008_admin_office_choices.py`
- `requirements.txt` (then edit it, below)
- `studentManagement\settings.py` (then edit it, below)

`apps.py` is `StudentsConfig`. The copied settings use `Students.apps.StudentsConfig`, `AUTH_USER_MODEL = "Students.User"`, and `Students.context_processors.user_shell`. The copied middleware list includes `Students.middleware.ForcePasswordChangeMiddleware`. Copy `middleware.py` with settings so `runserver` can load. Anonymous requests do not hit the password redirect.

Create `Students\views\__init__.py` yourself. Do not copy the finished one. The whole file is:

```python
# Import view modules from Students/urls.py.
# Leave this file empty until every view module is in this folder.
```

Replace `Students\urls.py` with:

```python
from django.urls import path

urlpatterns = []
```

`studentManagement\urls.py` already includes `Students.urls`. Leave that file.

### Do not copy

- anything under `Students\views\` except the empty `__init__.py` you just wrote
- `Students\urls.py` from SOURCE
- `Students\search.py`, `Students\reports.py`
- `Students\management\commands\seed_bulk.py`
- `Students\tests\`
- anything under `edutrack\templates\` or `edutrack\static\`
- `db.sqlite3`, `__pycache__`, `venv`, `.env`

### requirements.txt

SOURCE pins `Django==5.2.17` and `dj-database-url==3.1.2` and has no PostgreSQL driver. DEST currently pins `Django==6.1.1` and `psycopg2-binary==2.9.13`.

After copying SOURCE `requirements.txt`, add one pinned line and do not put `psycopg2-binary` back:

```text
psycopg[binary]==3.2.9
```

If pip says that version does not exist, run `pip index versions psycopg` and pin the latest 3.x it prints. Django talks to PostgreSQL through `psycopg` (version 3). `dj-database-url` is already in the file.

### settings.py — DATABASE_URL

Copying SOURCE `settings.py` sets `AUTH_USER_MODEL`, the context processor, the password-change middleware, console email, and the South African language and timezone. SOURCE still uses SQLite. Replace the `DATABASES` block. Add these imports at the top of the file, with the other imports:

```python
import os

import dj_database_url
```

Replace `DATABASES` with:

```python
# Set this in the shell before migrate, runserver, or seed_demo.
# postgres://edutrack:edutrack@localhost:5432/edutrack
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
if not DATABASE_URL:
    raise RuntimeError(
        "Set DATABASE_URL. Example: postgres://edutrack:edutrack@localhost:5432/edutrack"
    )

DATABASES = {
    "default": dj_database_url.parse(DATABASE_URL, conn_max_age=600),
}
```

Do not leave a `django.db.backends.sqlite3` entry in `DATABASES`.

### PostgreSQL, then migrate

1. Install PostgreSQL locally and start the server.
2. In `psql` or pgAdmin, connected to the `postgres` database (not to `edutrack`):

```sql
CREATE USER edutrack WITH PASSWORD 'edutrack';
CREATE DATABASE edutrack OWNER edutrack;
```

If a failed migrate already used this database, drop it while connected to `postgres`, then create it again:

```sql
DROP DATABASE IF EXISTS edutrack;
CREATE DATABASE edutrack OWNER edutrack;
```

3. From `DEST`, new virtual environment (the old one may still have Django 6):

```powershell
cd studentManagement
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
$env:DATABASE_URL = "postgres://edutrack:edutrack@localhost:5432/edutrack"
python manage.py migrate
python manage.py seed_demo
python manage.py showmigrations Students
python manage.py check
python manage.py runserver
```

`showmigrations` lists `0001` through `0008` as applied. Open `http://127.0.0.1:8000/`. A 404 is the right result. `http://127.0.0.1:8000/admin/` should show Django's admin login. `/login/` does not exist yet.

`DATABASE_URL` is a shell variable for this project. Do not commit `.env`.

### Commits, push, pull request

```powershell
git add Students studentManagement\settings.py requirements.txt
git status
```

`git status` should not list `db.sqlite3`, `venv`, `__pycache__`, or view modules.

```powershell
git commit -m "Replace Students models and migrations with the custom user history."
```

Second commit, if settings and requirements were not in the first (stage only those files if the first commit already has the models):

```powershell
git commit -m "Pin Django 5.2.17 and read PostgreSQL from DATABASE_URL."
```

If both sets of files are still unstaged, make the two commits in that order (models and migrations first, settings and requirements second). Push only after both exist.

```powershell
git push -u origin phelokazi/foundation
```

Open a pull request into `main`. Ask for a merge commit. After it is merged, everyone else clones or pulls `main` before they branch.

### What you explain

- URL: none of the EduTrack pages yet. `/` 404s. `/admin/` is Django's own admin on `Students.User`.
- Code: `Students.User` in `Students/models.py` (`AUTH_USER_MODEL`).
- SDD field: `User.role` (admin, lecturer, student).

---

## 2. Sandile Buthelezi — login, logout, forced password change

Branch: `sandile/auth`

Start only after Phelokazi's pull request is merged.

```powershell
git checkout main
git pull origin main
git config user.name "Sandile Buthelezi"
git config user.email "YOUR-GITHUB-EMAIL"
git checkout -b sandile/auth
```

Pull reminder: activate `venv`, set `DATABASE_URL`, `pip install -r requirements.txt`, `python manage.py migrate`.

`force_password_change` is a function in `Students/views/admin_views.py`, not in `auth_views.py`. Importing that function loads the whole module, and the module imports `reports.institutional_report`. You copy both files. You register only the password-change route. Karabo and Lesibana add the other routes inside that file later. Do not copy `admin_views.py` "for them" and also wire their pages.

### Copy

- `Students\views\auth_views.py`
- `Students\views\admin_views.py`
- `Students\reports.py`
- `edutrack\templates\auth\landing.html` (overwrite)
- `edutrack\templates\auth\login.html`
- `edutrack\templates\auth\force_password_change.html`
- `edutrack\templates\auth\forgot_password.html`
- `edutrack\templates\auth\forgot_password_done.html`
- `edutrack\templates\auth\reset_password.html`
- `edutrack\templates\auth\reset_password_done.html`
- `edutrack\templates\auth\password_reset_email.txt`
- `edutrack\templates\auth\password_reset_subject.txt`
- `edutrack\templates\403.html`
- `edutrack\templates\403_csrf.html`
- `edutrack\static\css\landing.css` (overwrite)
- `edutrack\static\js\landing.js` (overwrite)
- `edutrack\static\js\login.js`

`middleware.py` is already on `main`. Do not copy it again. Settings already lists `ForcePasswordChangeMiddleware`.

In `studentManagement\urls.py` add this line under the imports:

```python
handler403 = "django.views.defaults.permission_denied"
```

Replace `Students\urls.py` with:

```python
from django.urls import path

from .views.admin_views import force_password_change
from .views.auth_views import (
    dashboard_redirect,
    forgot_password,
    home,
    login_view,
    logout_view,
    password_reset_complete,
    password_reset_confirm,
    password_reset_done,
)

urlpatterns = [
    path("", home, name="home"),
    path("login/", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("dashboard/", dashboard_redirect, name="dashboard_redirect"),
    path("password/change/", force_password_change, name="force_password_change"),
    path("password/forgot/", forgot_password, name="forgot_password"),
    path("password/forgot/done/", password_reset_done, name="password_reset_done"),
    path(
        "password/reset/<uidb64>/<token>/",
        password_reset_confirm,
        name="password_reset_confirm",
    ),
    path("password/reset/complete/", password_reset_complete, name="password_reset_complete"),
]
```

Leave `views\__init__.py` empty.

### Do not copy

- `user_admin_views.py`, `student_views.py`, `lecturer_views.py`, `conduct_views.py`, `search_views.py`, `report_views.py`, `export_views.py`, `audit_views.py`, `archive_views.py`, `analytics_views.py`
- `Students\search.py`, `Students\tests\`, `seed_bulk.py`
- account, course, grade, attendance, report, search, audit, or archive templates
- `base.html` and `_nav_links.html` (your auth pages do not extend `base.html`)
- `db.sqlite3`, `__pycache__`

### Check

`python manage.py check` then `runserver`.

- `http://127.0.0.1:8000/` returns the landing page.
- `http://127.0.0.1:8000/login/` returns the sign-in form.
- `http://127.0.0.1:8000/password/forgot/` returns the reset form.

A successful sign-in calls `dashboard_redirect`, which looks up `admin_dashboard`, `lecturer_roster`, or `student_dashboard`. Those names are not registered yet, so submitting the form raises `NoReverseMatch` until later pull requests. Prove your pages with GET. Forgot-password mail prints in the `runserver` window.

### Commits and pull request

```powershell
git add Students\views\auth_views.py Students\urls.py studentManagement\urls.py edutrack\templates\auth edutrack\templates\403.html edutrack\templates\403_csrf.html edutrack\static\css\landing.css edutrack\static\js\landing.js edutrack\static\js\login.js
git commit -m "Add sign-in, sign-out, and the console password-reset pages."

git add Students\views\admin_views.py Students\reports.py Students\urls.py edutrack\templates\auth\force_password_change.html
git commit -m "Send default-password users to the forced password change page."

git push -u origin sandile/auth
```

Pull request into `main`. Merge commit. Do not squash.

If `Students\urls.py` is in both commits, that is fine: commit 1 has the auth routes, commit 2 adds `password/change/`. Stage the password route only in the second commit if you want them split that way. Push after both commits.

### What you explain

- URL: `/login/`
- View: `login_view` in `Students/views/auth_views.py`
- SDD field: `User.username` (the 8-digit User ID)

Also be ready for `/password/change/` and `force_password_change`.

---

## 3. Karabo Phofu — admin users

Branch: `karabo/user-admin`

Start after Sandile's pull request is merged. `admin_views.py` and `reports.py` are already on `main` because the password view lives in that module. Do not copy them again.

```powershell
git checkout main
git pull origin main
git config user.name "Karabo Phofu"
git config user.email "YOUR-GITHUB-EMAIL"
git checkout -b karabo/user-admin
```

Same migrate reminder as the top of this guide.

### Copy

- `Students\views\user_admin_views.py`
- `edutrack\templates\base.html`
- `edutrack\templates\components\_pagination.html`
- `edutrack\templates\accounts\user_list.html`
- `edutrack\templates\accounts\user_edit.html`
- `edutrack\templates\students\registration.html`
- `edutrack\templates\students\edit_student.html`
- `edutrack\templates\analytics\dashboard.html`
- `edutrack\static\css\custom-theme.css`
- `edutrack\static\js\app-shell.js`

Write `edutrack\templates\components\_nav_links.html` yourself. Do not copy the finished file. It calls `{% url %}` for every portal, and a missing name crashes every page that extends `base.html`. Your file:

```html
{% with current=request.resolver_match.url_name %}
{% if shell_user.role == "admin" %}
<a class="sidebar-link {% if current == 'admin_dashboard' %}active{% endif %}" href="{% url 'admin_dashboard' %}">Dashboard</a>
<a class="sidebar-link {% if current == 'admin_user_list' or current == 'admin_edit_user' %}active{% endif %}" href="{% url 'admin_user_list' %}">Users</a>
<a class="sidebar-link {% if current == 'admin_create_user' %}active{% endif %}" href="{% url 'admin_create_user' %}">Create User</a>
{% endif %}
{% endwith %}
```

### Edit Students\urls.py

Extend the existing admin import. Keep Sandile's auth imports and routes.

```python
from .views.admin_views import (
    admin_dashboard,
    create_user,
    force_password_change,
)
from .views.user_admin_views import (
    admin_delete_student,
    admin_delete_user,
    admin_edit_student,
    admin_edit_user,
    admin_reset_password,
    admin_toggle_active,
    admin_user_list,
)
```

Add these paths to `urlpatterns`:

```python
    path("admin-panel/", admin_dashboard, name="admin_dashboard"),
    path("admin-panel/users/", admin_user_list, name="admin_user_list"),
    path("admin-panel/users/create/", create_user, name="admin_create_user"),
    path("admin-panel/users/<str:user_id>/edit/", admin_edit_user, name="admin_edit_user"),
    path("admin-panel/users/<str:user_id>/active/", admin_toggle_active, name="admin_toggle_active"),
    path("admin-panel/users/<str:user_id>/delete/", admin_delete_user, name="admin_delete_user"),
    path(
        "admin-panel/users/<str:user_id>/reset-password/",
        admin_reset_password,
        name="admin_reset_password",
    ),
    path(
        "admin-panel/students/<str:student_number>/edit/",
        admin_edit_student,
        name="admin_edit_student",
    ),
    path(
        "admin-panel/students/<str:student_number>/delete/",
        admin_delete_student,
        name="admin_delete_student",
    ),
```

Do not add course, search, audit, archive, report, or export paths.

`students/registration.html` looks up the name `admin_dashboard` for its Cancel link, so that path has to exist. `analytics/dashboard.html` also looks up `course_list`, `admin_allocate_course`, `admin_export_csv`, `admin_reports`, and `student_report`. Those names are still missing, so opening `/admin-panel/` errors until Lesibana and Kyere add them. Create User, the user list, edit, deactivate, and delete do not need those names.

Sign in as `20010001` / `Password123!`, set a new password on `/password/change/`, then go to `http://127.0.0.1:8000/admin-panel/users/` yourself. The redirect to `/admin-panel/` still errors. Lecturer and student sign-in still error on the missing role home. That is expected.

### Do not copy

- `admin_views.py`, `reports.py`, `auth_views.py` (already on `main`)
- `student_views.py` and the other view modules listed for Lesibana and Kyere
- course templates, grade templates, `search.py`, `tests\`, `seed_bulk.py`
- the finished `_nav_links.html`
- `db.sqlite3`, `__pycache__`

### Commits and pull request

```powershell
git add Students\views\user_admin_views.py Students\urls.py
git commit -m "Add admin pages to list, edit, deactivate, and delete users."

git add edutrack\templates\base.html edutrack\templates\components edutrack\templates\accounts edutrack\templates\students\registration.html edutrack\templates\students\edit_student.html edutrack\templates\analytics\dashboard.html edutrack\static\css\custom-theme.css edutrack\static\js\app-shell.js
git commit -m "Add the account screens and the signed-in page shell."

git push -u origin karabo/user-admin
```

Pull request into `main`. Merge commit. Do not squash.

### What you explain

- URL: `/admin-panel/users/<user_id>/active/`
- View: `admin_toggle_active` in `Students/views/user_admin_views.py`
- SDD field: `User.is_active` (deactivate keeps the row; delete removes it)

---

## 4. Lesibana Legodi — courses, enrolment, student profile

Branch: `lesibana/courses-enrolment`

Start after Karabo's pull request is merged.

```powershell
git checkout main
git pull origin main
git config user.name "Lesibana Legodi"
git config user.email "YOUR-GITHUB-EMAIL"
git checkout -b lesibana/courses-enrolment
```

Same migrate reminder.

Course functions already live in `admin_views.py` on `main` (`course_list`, `create_course_view`, `edit_course_view`, `allocate_course_view`, `delete_course_view`). You add their routes and templates. You do not copy `admin_views.py` again.

`student_views.py` is one module. It also contains the student dashboard, marks, attendance, report, and transcript functions. Copy the whole file. Register only profile and module registration. Kyere adds the other `path()` lines later. Importing the module does not need those templates.

### Copy

- `Students\views\student_views.py`
- `edutrack\templates\courses\catalog.html`
- `edutrack\templates\courses\edit.html`
- `edutrack\templates\courses\module_registration.html`
- `edutrack\templates\teachers\assign_course.html`
- `edutrack\templates\students\profile.html`

### Edit Students\urls.py

Add to the existing `admin_views` import:

```python
    allocate_course_view,
    course_list,
    create_course_view,
    delete_course_view,
    edit_course_view,
```

Add:

```python
from .views.student_views import module_registration, student_profile
```

Add paths:

```python
    path("student/modules/", module_registration, name="student_module_registration"),
    path("student/profile/", student_profile, name="student_profile"),
    path("admin-panel/courses/", course_list, name="course_list"),
    path("admin-panel/courses/create/", create_course_view, name="admin_create_course"),
    path("admin-panel/courses/<str:course_id>/edit/", edit_course_view, name="admin_edit_course"),
    path("admin-panel/courses/allocate/", allocate_course_view, name="admin_allocate_course"),
    path("admin-panel/courses/<str:course_id>/delete/", delete_course_view, name="admin_delete_course"),
```

### Edit the trimmed nav

In `edutrack\templates\components\_nav_links.html`, add the student block and the two course links. Keep Karabo's user links. Still leave out search, audit, archive, reports, conduct, export, and the lecturer block.

```html
{% with current=request.resolver_match.url_name %}
{% if shell_user.role == "student" %}
<a class="sidebar-link {% if current == 'student_module_registration' %}active{% endif %}" href="{% url 'student_module_registration' %}">Module Registration</a>
<a class="sidebar-link {% if current == 'student_profile' %}active{% endif %}" href="{% url 'student_profile' %}">My Profile</a>
{% elif shell_user.role == "admin" %}
<a class="sidebar-link {% if current == 'admin_dashboard' %}active{% endif %}" href="{% url 'admin_dashboard' %}">Dashboard</a>
<a class="sidebar-link {% if current == 'course_list' or current == 'admin_create_course' %}active{% endif %}" href="{% url 'course_list' %}">Academics</a>
<a class="sidebar-link {% if current == 'admin_allocate_course' %}active{% endif %}" href="{% url 'admin_allocate_course' %}">Allocate Course</a>
<a class="sidebar-link {% if current == 'admin_user_list' or current == 'admin_edit_user' %}active{% endif %}" href="{% url 'admin_user_list' %}">Users</a>
<a class="sidebar-link {% if current == 'admin_create_user' %}active{% endif %}" href="{% url 'admin_create_user' %}">Create User</a>
{% endif %}
{% endwith %}
```

`/admin-panel/` still errors: the dashboard template looks up `admin_export_csv`, `admin_reports`, and `student_report`, which Kyere adds. Course list, create, edit, allocate, and the student profile and module pages should open.

Student sign-in still redirects to `student_dashboard`, which is not registered. After the password change, open `/student/profile/` or `/student/modules/` directly.

### Do not copy

- `lecturer_views.py`, `conduct_views.py`, `search_views.py`, `report_views.py`, `export_views.py`, `audit_views.py`, `archive_views.py`, `analytics_views.py`
- grade, attendance, report, search, audit, or archive templates
- `pdf-export.js`, `search.py`, `tests\`, `seed_bulk.py`
- the finished `_nav_links.html`
- `db.sqlite3`, `__pycache__`

### Commits and pull request

```powershell
git add Students\urls.py edutrack\templates\courses\catalog.html edutrack\templates\courses\edit.html edutrack\templates\teachers\assign_course.html edutrack\templates\components\_nav_links.html
git commit -m "Add course catalog, edit, allocate, and delete routes."

git add Students\views\student_views.py Students\urls.py edutrack\templates\students\profile.html edutrack\templates\courses\module_registration.html
git commit -m "Add student profile edit and module enrolment."

git push -u origin lesibana/courses-enrolment
```

Pull request into `main`. Merge commit. Do not squash.

### What you explain

- URL: `/student/modules/`
- View: `module_registration` in `Students/views/student_views.py`
- SDD field: `Enrollment` (`student`, `course`, `enrollment_date`)

---

## 5. Kyere Ephraim — marks, attendance, and the remaining pages

Branch: `kyere/marks-reports`

You are last. You add every view module and template that is still absent, the routes for the student functions already in `student_views.py`, the finished nav, the tests, and a README that tells the group how to migrate PostgreSQL and run `seed_demo`.

Start after Lesibana's pull request is merged.

```powershell
git checkout main
git pull origin main
git config user.name "Kyere Ephraim"
git config user.email "YOUR-GITHUB-EMAIL"
git checkout -b kyere/marks-reports
```

Same migrate reminder. Do not copy `student_views.py`, `admin_views.py`, `user_admin_views.py`, `auth_views.py`, or `reports.py` again.

### Copy — view modules and helpers

- `Students\views\lecturer_views.py`
- `Students\views\conduct_views.py`
- `Students\views\search_views.py`
- `Students\views\report_views.py`
- `Students\views\export_views.py`
- `Students\views\audit_views.py`
- `Students\views\archive_views.py`
- `Students\views\analytics_views.py`
- `Students\search.py`
- `Students\management\commands\seed_bulk.py`
- `Students\views\__init__.py` from SOURCE, in the same commit as these modules (every module it imports is now in the folder)

### Copy — templates and static

- `edutrack\templates\teachers\list.html`
- `edutrack\templates\grades\entry_grid.html`
- `edutrack\templates\grades\bulk_mark_entry.html`
- `edutrack\templates\grades\publish.html`
- `edutrack\templates\grades\performance.html`
- `edutrack\templates\attendance\mark_register.html`
- `edutrack\templates\attendance\history.html`
- `edutrack\templates\disciplinary\incident_form.html`
- `edutrack\templates\disciplinary\history.html`
- `edutrack\templates\search\system_search.html`
- `edutrack\templates\reports\institutional.html`
- `edutrack\templates\reports\student_report.html`
- `edutrack\templates\reports\academic_transcript.html`
- `edutrack\templates\reports\export_csv.html`
- `edutrack\templates\analytics\lecturer.html`
- `edutrack\templates\audit\log.html`
- `edutrack\templates\admin\archive.html`
- `edutrack\templates\components\_nav_links.html` (overwrite the trimmed file with the finished one)
- `edutrack\static\js\pdf-export.js`

### Copy — tests

Copy the whole `Students\tests\` folder:

- `helpers.py`
- `test_admin_exports.py`
- `test_admin_portal.py`
- `test_analytics.py`
- `test_archive.py`
- `test_audit.py`
- `test_conduct_history.py`
- `test_core.py`
- `test_delete_records.py`
- `test_domain_records.py`
- `test_institutional_report.py`
- `test_lecturer_portal.py`
- `test_password_change.py`
- `test_password_reset.py`
- `test_publish_marks.py`
- `test_search.py`
- `test_seed_bulk.py`
- `test_student_portal.py`
- `test_user_management.py`

Copy tests only in this branch. Earlier branches would fail them because the URL names did not exist yet.

### Edit Students\urls.py

Add the imports and paths that are in SOURCE `Students\urls.py` and are not already in your file. Extend `student_views` rather than importing only the two names Lesibana added:

```python
from .views.analytics_views import lecturer_analytics
from .views.archive_views import admin_archive, admin_archive_course, admin_archive_user
from .views.audit_views import admin_audit_log
from .views.conduct_views import (
    admin_conduct_export,
    admin_conduct_history,
    student_conduct_record,
)
from .views.export_views import admin_export_csv
from .views.lecturer_views import (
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
from .views.report_views import admin_reports
from .views.search_views import admin_search
from .views.student_views import (
    academic_transcript,
    module_registration,
    student_attendance,
    student_dashboard,
    student_marks,
    student_performance_json,
    student_profile,
    student_report,
)
```

Add the paths from SOURCE that your file does not have yet:

```python
    path("student/dashboard/", student_dashboard, name="student_dashboard"),
    path("student/performance.json", student_performance_json, name="student_performance_json"),
    path("student/marks/", student_marks, name="student_marks"),
    path("student/attendance/", student_attendance, name="student_attendance"),
    path("student/report/", student_report, name="student_report"),
    path("student/transcript/", academic_transcript, name="student_transcript"),
    path("student/conduct/", student_conduct_record, name="student_conduct_record"),
    path("lecturer/roster/", roster_view, name="lecturer_roster"),
    path("lecturer/assessments/new/", assessment_create_view, name="lecturer_assessment_create"),
    path(
        "lecturer/assessments/<int:assessment_id>/delete/",
        lecturer_delete_assessment,
        name="lecturer_delete_assessment",
    ),
    path("lecturer/marks/", mark_entry_view, name="lecturer_mark_entry"),
    path(
        "lecturer/courses/<str:course_id>/assessments/<int:assessment_id>/marks/",
        bulk_mark_entry,
        name="lecturer_bulk_mark_entry",
    ),
    path(
        "lecturer/courses/<str:course_id>/attendance/",
        mark_attendance,
        name="lecturer_mark_attendance",
    ),
    path(
        "lecturer/courses/<str:course_id>/marksheet.csv",
        export_marksheet_csv,
        name="lecturer_export_marksheet",
    ),
    path("lecturer/conduct/", conduct_log_view, name="lecturer_conduct"),
    path("lecturer/search/", admin_search, name="lecturer_search"),
    path("lecturer/analytics/", lecturer_analytics, name="lecturer_analytics"),
    path("lecturer/publish/", lecturer_publish_marks, name="lecturer_publish_marks"),
    path("admin-panel/search/", admin_search, name="admin_search"),
    path("admin-panel/audit-log/", admin_audit_log, name="admin_audit_log"),
    path("admin-panel/archive/", admin_archive, name="admin_archive"),
    path("admin-panel/users/<str:user_id>/archive/", admin_archive_user, name="admin_archive_user"),
    path(
        "admin-panel/courses/<str:course_id>/archive/",
        admin_archive_course,
        name="admin_archive_course",
    ),
    path("admin-panel/reports/", admin_reports, name="admin_reports"),
    path("admin-panel/conduct/", admin_conduct_history, name="admin_conduct_history"),
    path("admin-panel/conduct/export.csv", admin_conduct_export, name="admin_conduct_export"),
    path("admin-panel/export/csv/", admin_export_csv, name="admin_export_csv"),
```

After this edit, compare your `urlpatterns` with SOURCE `Students\urls.py`. The names should match. Keep the direct imports. The finished `__init__.py` can stay as well, now that every module exists.

`archive_views.py` imports `_is_last_active_admin` from `user_admin_views.py`, which is already on `main`.

### README

Edit `README.md` at the root of the SWE_G4 clone. Do not copy SOURCE's parent `README.md`: that file describes a different remote and SQLite. Write short steps for this remote:

1. Clone `https://github.com/Group-four-SWE/SWE_G4.git` and `cd` into `studentManagement`.
2. `python -m venv venv`, then `venv\Scripts\activate`.
3. `pip install -r requirements.txt` (Django 5.2.17, `dj-database-url`, `psycopg[binary]`).
4. Create the PostgreSQL role and database (`edutrack` / `edutrack`) if this machine does not have them.
5. Set `DATABASE_URL` to `postgres://edutrack:edutrack@localhost:5432/edutrack`.
6. `python manage.py migrate`
7. `python manage.py seed_demo`
8. `python manage.py runserver`
9. Demo User IDs `20010001`, `30010002`, `42104938`, password `Password123!`, then the forced change at `/password/change/`.

Say what the archive page actually does: an admin sets `is_archived` by hand at `/admin-panel/archive/`. Say what search actually does: `/admin-panel/search/` and `/lecturer/search/`. Say what the report actually does: department and course filters at `/admin-panel/reports/`, and PDF through `pdf-export.js` on that page and on `/student/report/`.

### Do not copy

- files already committed by Phelokazi, Sandile, Karabo, or Lesibana
- `db.sqlite3`, `__pycache__`, `venv`, `.env`
- a second `0001` migration

### Check

```powershell
python manage.py check
python manage.py runserver
```

Sign in as each demo user, change `Password123!` once, and confirm the landing page for that role. Then walk `EduTrack-Project\docs\CMPG224 Test Cases EduTrack.docx`.

`python manage.py test Students` once the tests folder is in the branch. Fix a failure that comes from a file you just added. Do not add a feature that is not in the test-case document.

### Commits and pull request

```powershell
git add Students\views Students\search.py Students\urls.py
git commit -m "Add mark entry, attendance, publish, conduct, search, reports, CSV, audit, and archive routes."

git add edutrack README.md Students\tests Students\management\commands\seed_bulk.py
git commit -m "Add the remaining templates, PDF export, tests, and PostgreSQL run steps."

git push -u origin kyere/marks-reports
```

Pull request into `main`. Merge commit. Do not squash.

The first commit message covers pages that exist in those view files. It does not claim a 30-minute logout, a 3-try lock, student search, a report date range, or an automatic 3–5 year archive.

### What you explain

- URL: `/lecturer/publish/`
- View: `lecturer_publish_marks` in `Students/views/lecturer_views.py`
- SDD field: `Assessment.published`

---

## Merge order checklist

- [ ] Phelokazi: `phelokazi/foundation` merged into `main` with a merge commit. `migrate` and `seed_demo` work on an empty PostgreSQL database. `/` may 404.
- [ ] Everyone pulls `main`.
- [ ] Sandile: `sandile/auth` merged. `/` and `/login/` load. `/password/change/` exists.
- [ ] Everyone pulls `main` and runs `migrate`.
- [ ] Karabo: `karabo/user-admin` merged. `/admin-panel/users/` lists users. `/admin-panel/` may still error.
- [ ] Everyone pulls `main` and runs `migrate`.
- [ ] Lesibana: `lesibana/courses-enrolment` merged. Course catalog and `/student/modules/` load.
- [ ] Everyone pulls `main` and runs `migrate`.
- [ ] Kyere: `kyere/marks-reports` merged. Role homes load after the password change. README documents `DATABASE_URL`, `migrate`, and `seed_demo`.
- [ ] Group walk-through against `EduTrack-Project\docs\CMPG224 Test Cases EduTrack.docx`.
