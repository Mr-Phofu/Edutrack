EduTrack — private project copy
===============================

This folder is Ephraim's finished EduTrack Django app (not the group SWE_G4 repo).
Do NOT copy this into SWE_G4 and push. Group members need to implement features
themselves via Feature Tracker and their own commits (for marks).

Private GitHub: https://github.com/sudoEphraim/EDUTRACK.git

- studentManagement/     = working Django app
- docs/                  = feature documentation (open docs/index.html)
- SWE_G4-extras/         = extra files that lived outside studentManagement

Run locally (SQLite is gitignored — create it with migrate + seed_demo):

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
