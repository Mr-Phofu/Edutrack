EduTrack — see README.md
=========================

CMPG224 Group 4 student information system.
https://github.com/sudoEphraim/EDUTRACK.git

The page GitHub shows, and the one to open first, is README.md.

  docs/TEAM_GUIDE.md                  — portals, login, RBAC, formulas
  docs/index.html                     — feature list (open in a browser)
  docs/edutrack-meeting-briefing.tex  — meeting speaking script
  docs/README_COMPILE.txt             — pdflatex for the .tex file

Run (SQLite is gitignored — create it with migrate + seed_demo):

  cd studentManagement
  python -m venv venv
  venv\Scripts\activate
  pip install -r requirements.txt
  python manage.py migrate
  python manage.py seed_demo
  python manage.py runserver

Then open http://127.0.0.1:8000/login/

Demo accounts: 20010001 / 30010002 / 42104938
Password: Password123!
First login forces a new password. Re-run: python manage.py seed_demo
