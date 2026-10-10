# EduTrack team guide

Read this if you need to demo the app or answer “how does that work?” in a meeting. Code paths are relative to `studentManagement/`.

For a full speaking script (URLs, function names, viva answers), use [edutrack-meeting-briefing.tex](edutrack-meeting-briefing.tex). Compile it with pdflatex; see [README_COMPILE.txt](README_COMPILE.txt). Feature cards with file lists live in [index.html](index.html) — open that file in a browser. It is not part of the running site.

This is Group 4’s EduTrack repo. SWE_G4 is the other group remote.

## Three portals

The sidebar in `edutrack/templates/components/_nav_links.html` hides the other roles’ links, but that is not the real lock. Every protected view uses a decorator in `Students/decorators.py`. Wrong role → HTTP 403. Not signed in → login page.

### Student (`/student/dashboard/`)

**Can**

- See own enrolled courses, **published** marks, weighted finals, attendance, conduct score
- Print a transcript
- Enrol in a course, or drop one that has no marks yet
- Edit own e-mail and phone

**Cannot**

- Enter or publish marks
- Open user management, system search, audit, archive, or the institutional report
- See another student’s marks (`_current_student` always loads `request.user`)
- Change student number, name, date of birth, or enrolment status on the profile page

If a student hits `/lecturer/roster/` or `/admin-panel/`, they get 403.

### Lecturer (`/lecturer/roster/`)

**Can** (own courses only)

- Roster, assessments, single and bulk mark entry, attendance register
- Publish / unpublish assessments
- CSV marksheet
- Conduct log (merits / demerits)
- Search and analytics limited to assigned courses

**Cannot**

- Create or delete user accounts, reset passwords
- Open the audit log, archive, or admin CSV hub
- Work on another lecturer’s course (`_owned_course` in `lecturer_views.py` → 403)

Admins also get 403 on lecturer URLs. `lecturer_required` does not accept admins.

Lecturer screens pass `published_only=False` into `course_mark_summary`, so they still see draft marks. Students never get that flag.

### Admin (`/admin-panel/`)

**Can**

- Create / edit / deactivate users, reset password to the default, delete with confirmation
- Courses, allocate lecturer or enrol student
- System search, audit log, archive/restore, institutional report, CSV exports, conduct history
- Edit a student profile including date of birth and enrolment status

**Cannot**

- Use lecturer mark-entry or the attendance register (403)
- Deactivate, delete, or archive **their own** account
- Remove the last active admin
- Turn a student ID into an admin or lecture role (S, A, and L are different IDs)

`/admin/` is Django’s built-in admin. `/admin-panel/` is EduTrack. Do not mix those up when you talk.

## Login flow

Order of pages:

1. **Landing** `/` — `home` in `Students/views/auth_views.py`, template `edutrack/templates/auth/landing.html`. Public. If you are already signed in, this redirects to the dashboard.
2. **Login** `/login/` — `login_view`. The HTML field is named `username`; the label says User ID. That ID is stored in `User.username`. `LoginForm` accepts `S`/`A`/`L` plus 7 digits, and it blocks archived accounts. Demo: admin `A0010001`, lecturer `L0010002`, student `S2104938`, password `Password123!`.
3. **Force password** `/password/change/` — if the password is still `Password123!`. Middleware: `ForcePasswordChangeMiddleware` in `Students/middleware.py`. No role decorator; every role has to get past this. Logout and reset URLs are exempt so you are not stuck in a loop.
4. **Dashboard** `/dashboard/` — `dashboard_redirect` reads `request.user.role` and sends you to student dashboard, lecturer roster, or admin panel.

Sign-out is POST only (`logout_view` + confirm modal in `base.html`), not a GET link.

Forgot password: `/password/forgot/`. Reset mail prints in the runserver console.

## RBAC decorators

File: `Students/decorators.py`.

| Decorator | Who gets in |
|-----------|-------------|
| `student_required` | `role == student` and the ID starts with S |
| `lecturer_required` | `role == lecturer` and the ID starts with L |
| `admin_required` | `role == admin` and the ID starts with A |
| `admin_or_lecturer_required` | admin or lecturer |

Each one also calls `is_valid_user_id_for_role`, so an S ID cannot sit in an admin or lecture role.

## User IDs

Rules in `Students/utils.py`, same shape as the original app:

- Student: **S** and 7 digits (demo: `S2104938`).
- Admin: **A** and 7 digits (demo: `A0010001`).
- Lecture: **L** and 7 digits (demo: `L0010002`).

An L ID cannot be saved as an admin, and an A ID cannot be saved as a lecture. `seed_demo` deletes older numeric demo IDs if they are still in the database.

## Attendance formula

Status letters: **P** present, **L** late, **A** absent, **E** excused.

```
percentage = (present + late) / (present + late + absent) × 100
```

Excused is left out of both the top and the bottom. It does not help and it does not hurt. If nothing counts, the percentage is empty.

The **80% sub-minimum** is `ATTENDANCE_SUB_MINIMUM` in `utils.py`. The student attendance page warns below that line.

Institutional “at risk” attendance is a **different** number: **75%** (`AT_RISK_ATTENDANCE` in `Students/reports.py`). If someone asks in a meeting, say both: 80% for the attendance warning, 75% for at-risk on the admin report. At-risk on that report also means a course mark below 50%.

## 75% vs 80% (distinction)

This trips people up. Both constants are in `Students/utils.py`.

| Constant | Value | Used for |
|----------|-------|----------|
| `DISTINCTION_MIN` | **75%** | `mark_outcome` (“Distinction”), `is_distinction`, transcript standing (`Distinction / Cum Laude`) |
| `REPORT_DISTINCTION_MIN` | **80%** | Distinction **badge** on the academic report page only, same cutoff as SA **level 7** |

SA levels: 80–100 → 7, 70–79 → 6, then 60, 50, 40, 30, and 0–29 → 1.

A student on 76% is Distinction on the transcript and in `mark_outcome`, but does **not** get the report-page badge. That is how the product works, not a bug to “fix” in the meeting.

Pass is 50%. 40–49% is supplementary. Below 40% is fail.

## Published marks

Model: `Assessment.published` (default **True**) and `published_at`. A new assessment is visible to students unless the lecturer unpublishes it.

Student marks, transcript, report, and student dashboard call `course_mark_summary(..., published_only=True)` in `utils.py`. Unpublished assessments are ignored there.

Lecturers publish or unpublish at `/lecturer/publish/` (`lecturer_publish_marks`).

Weighted finals: unmarked assessments are skipped and the remaining weights are re-scaled to 100%.

## Campus office dropdown

Admins are not free-text office numbers. `Admin.OFFICE_CHOICES` in `models.py` is a fixed list (Faculty Admin, Registry, Examinations, Student Affairs, IT Services, Finance, Library, HOD Office, Admissions, Academic Support, Residences, Campus Control). Blank is “Not assigned”.

Create/edit user forms use that list. Typing something like `B204` is rejected.

## Auto student numbers

On **Create User**, User ID is optional. Leave it blank and `CreateUserForm.clean()` calls `generate_user_id_for_role`:

- student → unused `S` + 7 digits (`generate_student_number`)
- admin → unused `A` + 7 digits
- lecturer → unused `L` + 7 digits

If you type an ID, it still has to match the role and must not already exist. Blank password becomes `Password123!`, and that person hits the force-change page on first login.

`Student.save()` also generates a number if `student_number` is empty.

## What to say in a meeting

Use [edutrack-meeting-briefing.tex](edutrack-meeting-briefing.tex) as the script. Sixty-second version is section 2. Walkthrough is the login flow above. “Where in the code?” → give the file and the function, not a guess.

Do not claim PostgreSQL, bcrypt, ReportLab, or an automated 3–5 year archive job. Those are in the SDD. This codebase uses SQLite, Django’s default password hasher (PBKDF2), html2pdf.js / browser print, and a manual archive flag.

FR03 is missing from the SDD matrix (jumps FR02 → FR04). There is no public self-registration URL. Treat FR03 as unspecified.
