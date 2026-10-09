EduTrack feature documentation (not the running app)
=====================================================

Open index.html in this folder in a browser:
  - Double-click the file, or
  - Right-click in VS Code / Cursor and choose "Open with Live Server"

This HTML is documentation only. It is not part of the Django site and has
no URL in the running app.

To run the real EduTrack app:

  cd "...\EduTrack-complete-DO-NOT-PUSH\studentManagement"
  python manage.py runserver

Then open http://127.0.0.1:8000/login/

Demo accounts (from seed_demo): 20010001 / 30010002 / 42104938
Password: Password123!
First login forces a new password. Re-run: python manage.py seed_demo
