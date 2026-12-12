# EduMetric — Relational Student Analytics Platform

A Flask + SQLite web application for college student records and academic performance.

## Features
- Admin login/logout and in-dashboard password change (current password verified; passwords stored as secure hashes)
- Dashboard with student, course, department and attendance statistics
- Student management: add, edit, search and delete
- Course and department records
- Marks management
- Attendance management
- Academic analytics and merit ranking
- Student CSV export
- Printable project summary report

## Tech stack
Python 3, Flask, SQLite (`sqlite3`), HTML5, CSS3, Gunicorn.

## Run locally
1. Install Python 3.10 or newer.
2. Open this folder in VS Code.
3. Create and activate a virtual environment:
   - Windows: `py -m venv .venv` then `.venv\Scripts\activate`
   - macOS/Linux: `python3 -m venv .venv` then `source .venv/bin/activate`
4. Install dependencies: `pip install -r requirements.txt`
5. Start: `python app.py`
6. Open `http://127.0.0.1:5000`

Default demo login (local only): `admin` / `admin123`.

## Deploy online with GitHub + Render
Flask is a backend application, so GitHub Pages alone cannot run it. Use GitHub to store the code and Render to host the live Flask service.

1. Create a new GitHub repository, e.g. `edumetric-student-analytics`.
2. Extract this ZIP and upload the project files to the repository (or push with Git).
3. On Render, choose **New → Web Service**, connect the GitHub repository.
4. Render should detect `render.yaml`; use:
   - Build command: `pip install -r requirements.txt`
   - Start command: `gunicorn app:app`
5. Add environment variables:
   - `SECRET_KEY`: a long random secret (Render can generate one)
   - `ADMIN_USERNAME`: your chosen admin username
   - `ADMIN_PASSWORD`: a strong password (set this privately in Render; do not commit it)
6. Deploy. Render will provide a public `https://...onrender.com` URL.

## Important deployment notes
- Change the demo admin password before sharing the live project.
- The default SQLite database is suitable for a college demo / small prototype. Some free hosting services use ephemeral storage, so data may reset after redeployment or service restart. For durable real-world data, configure a persistent disk or migrate to managed PostgreSQL.
- Do not upload real student personal data to a public demo. Use sample data only.
- `students.db`, `.env`, passwords and secret keys are excluded from Git by `.gitignore`.

## Project structure
```
Relational-Student-Analytics/
├── app.py
├── requirements.txt
├── Procfile
├── render.yaml
├── README.md
├── .gitignore
├── templates/
└── static/
```
