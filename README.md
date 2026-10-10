# EduTrack

EduTrack is CMPG224 Group 4’s student information system. It is a Django web app with three signed-in portals: **admin**, **lecturer**, and **student**. You log in with a User ID (that ID is the Django username): students `S` plus 7 digits, admins `A` plus 7 digits, lectures `L` plus 7 digits. Marks are stored as `score` (a percentage from 0 to 100) on the South African 1–7 scale, not GPA and not A–F letters.

This repository is the group EduTrack project. SWE_G4 is the other group remote.

## Django MTV / MVC

Django names the pattern Model–Template–View. In ordinary software-engineering language that is MVC.

- **Model** — tables and validation in `studentManagement/Students/models.py` (`User`, `Student`, `Lecture`, `Course`, `AssessmentMark`, and the rest).
- **View** (what the user sees) — HTML under `studentManagement/edutrack/templates/`.
- **Controller** (what Django calls a view function) — Python under `studentManagement/Students/views/`. Those functions take the request, check the role, talk to forms and models, and return a template or a redirect.

`AUTH_USER_MODEL` is `Students.User`. The database is SQLite (`studentManagement/db.sqlite3`), not PostgreSQL. That file is gitignored; you create it with migrate.

## Clone and run

You need Python 3.10+ (Django 5.2). From a terminal:

```bash
git clone https://github.com/sudoEphraim/EDUTRACK.git
cd EDUTRACK/studentManagement
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

macOS / Linux: `source venv/bin/activate`, then the same `pip` / `migrate` / `seed_demo` / `runserver` lines.

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) for the public landing page, or [http://127.0.0.1:8000/login/](http://127.0.0.1:8000/login/) to sign in.

EduTrack’s own admin UI is `/admin-panel/`. Django’s built-in admin is `/admin/`. Those are different sites.

## Demo accounts

Created by `python manage.py seed_demo`. The User ID is the username.

| Role     | User ID    | Password        | Lands on                 |
|----------|------------|-----------------|--------------------------|
| Admin    | `A0010001` | `Password123!`  | `/admin-panel/`          |
| Lecturer | `L0010002` | `Password123!`  | `/lecturer/roster/`      |
| Student  | `S2104938` | `Password123!`  | `/student/dashboard/`    |

**Forced password change.** First sign-in with `Password123!` redirects to `/password/change/` until you pick a different password. That is expected. Re-run `python manage.py seed_demo` to put the default password back. `seed_demo --reset` wipes the demo users and the two demo courses (`DEMO111`, `DEMO121`) first.

Forgot-password mail is printed in the `runserver` terminal (`EMAIL_BACKEND = console`). Nothing is sent over SMTP.

## Optional: `seed_bulk`

For search / load checks (NFR01), from `studentManagement/`:

```bash
python manage.py seed_bulk
```

That creates students `S8000000`–`S8000499`, lecturers `L8000000`–`L8000009`, and courses `BLK101`–`BLK120`. Password is `BulkSeed#2026` (not the default, so those accounts skip the forced-change page). `--clear` removes only those generated rows.

## Automatic archive

Users and courses that are 5 years old are archived. Records that have already been archived for 5 years are deleted. The last active admin is left alone. Newer rows, including `seed_demo`, are not touched.

```bash
python manage.py archive_expired
```

Opening `/admin-panel/archive/` runs the same job.

## Docs for the team

| File | What it is |
|------|------------|
| [docs/TEAM_GUIDE.md](docs/TEAM_GUIDE.md) | Portals, login flow, RBAC, IDs, attendance, 75% vs 80%, publish, office dropdown. Read this before a meeting. |
| [docs/index.html](docs/index.html) | Feature list (FR01–FR16 + extras) with URLs and code locations. Open in a browser. **Not** a Django route. |
| [docs/edutrack-meeting-briefing.tex](docs/edutrack-meeting-briefing.tex) | Speaking script for a viva / group meeting. Compile notes: [docs/README_COMPILE.txt](docs/README_COMPILE.txt). |

`README.txt` in this folder is a short pointer at this file.

## Folder map

```
EDUTRACK/
  README.md
  docs/                          # documentation only (no Django URL)
  studentManagement/             # the actual Django project — work from here
    manage.py
    requirements.txt
    db.sqlite3                   # created locally; gitignored
    studentManagement/           # project settings + root urls
    Students/                    # the EduTrack app
      models.py
      urls.py
      forms.py
      decorators.py              # student_required / lecturer_required / admin_required
      utils.py                   # ID rules, marks, attendance, conduct
      views/                     # auth, student, lecturer, admin, …
      management/commands/       # seed_demo, seed_bulk
    edutrack/templates/          # HTML
    edutrack/static/             # CSS / JS
  SWE_G4-extras/                 # extra files that sat outside studentManagement
```

Start in `studentManagement/Students/` for Python and `studentManagement/edutrack/templates/` for HTML.

## Database

SQLite. Engine is `django.db.backends.sqlite3` in `studentManagement/studentManagement/settings.py`. There is no Postgres server to start. If `db.sqlite3` is missing, `migrate` + `seed_demo` rebuilds a demo database.
