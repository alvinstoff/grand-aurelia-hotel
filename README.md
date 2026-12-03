# Grand Aurelia — Hotel Management System (Django + SQLite + Google OAuth)

Full-stack DBMS & Web Technologies capstone project integrating Labs 1–8, Google OAuth persistent authentication, and DB Browser for SQLite verification.

## Quick Setup
1. `python -m venv venv`
2. Activate venv (`venv\Scripts\activate` on Windows or `source venv/bin/activate` on Mac/Linux)
3. `pip install -r requirements.txt`
4. `python manage.py makemigrations hotel`
5. `python manage.py migrate`
6. `python manage.py seed_hotel`
8. `python manage.py runserver`

## Give OAuth Credentials here and run when running locally
7. $env:GOOGLE_CLIENT_ID="your-id"; $env:GOOGLE_CLIENT_SECRET="your-secret"
