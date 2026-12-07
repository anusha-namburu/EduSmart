# EduSmart – AI-Powered Personalized Learning & Education Management Platform

EduSmart is a full-stack, role-based education management and personalized learning platform built with **Python Flask**, **SQLite**, **Bootstrap 5**, **Chart.js**, **ReportLab**, and a transparent **Python-based AI course recommendation engine**.

---

## Key Features

- **Three Dedicated Roles & Dashboards**
  - **Student**: Personalized dashboard, searchable/filterable catalog, course enrollment, video & text lessons, downloadable PDF study materials, timed MCQ quizzes/examinations, progress tracking, discussion participation, notifications, and ReportLab PDF completion certificates.
  - **Teacher**: Instructor dashboard, course creation & thumbnail uploads, lesson & study material management, 4-option MCQ quiz builder, enrolled student tracking, quiz performance overview, and discussion responses.
  - **Administrator**: Executive dashboard, student & teacher account management, course approval/rejection workflow, category management, enrollment audit log, discussion/review moderation, Chart.js analytics, and downloadable PDF platform reports.
- **Transparent AI Course Recommendations**
  - Evaluates student interests, preferred categories, enrolled/completed courses, recent lesson history, quiz performance averages, and course ratings.
  - Displays a match score and human-readable explanations for every recommended course.
- **Timed Online Quiz & Examination System**
  - 4-option MCQs, live countdown timer with auto-submit, question navigator pills, next/previous navigation, automatic scoring, detailed answer review, history charts, and duplicate-submission protection.
- **Security & Architecture**
  - PBKDF2-SHA256 password hashing, per-session CSRF tokens, role-based route guards (`403` enforcement), HttpOnly/SameSite session cookies, parameterized SQLite queries, file extension & size validation, and `.env` configuration.
- **Modern UI/UX**
  - Responsive Bootstrap 5 interface in a blue, white, and light-purple palette with persistent Light/Dark mode toggle.

---

## Project Structure

```
edusmart/
├── .env.example
├── .gitignore
├── requirements.txt
├── README.md
├── ROADMAP_100_PRS.md
├── run.py
├── config.py
├── app/
│   ├── __init__.py            # App factory, blueprints, error handlers, CLI commands
│   ├── database.py            # SQLite schema (15 core tables + activity_logs)
│   ├── seed.py                # Sample data generator + SVG thumbnails + PDF guides
│   ├── security.py            # Hashing, CSRF, RBAC decorators, upload validation
│   ├── utils.py               # Progress recalculation, notifications, activity logs
│   ├── services/
│   │   ├── recommender.py     # Transparent Python AI recommendation engine
│   │   ├── quiz_service.py    # Timed quiz lifecycle & automatic evaluation
│   │   └── certificate_pdf.py # ReportLab PDF certificates & admin reports
│   ├── routes/
│   │   ├── main.py            # Landing page, catalog, course details, reviews
│   │   ├── auth.py            # Login, register, logout, profile & password settings
│   │   ├── student.py         # Student dashboard, learn workspace, progress, certs
│   │   ├── teacher.py         # Course CRUD, lessons, materials, quiz builder
│   │   ├── admin.py           # User mgmt, approvals, categories, moderation, reports
│   │   ├── quiz.py            # Timed exam runner, evaluation, history
│   │   ├── discussion.py      # Threaded course discussions & flagging
│   │   └── notification.py    # Notification center & unread API
│   ├── static/
│   │   ├── css/style.css
│   │   ├── js/main.js
│   │   ├── img/thumbnails/
│   │   └── uploads/
│   └── templates/
└── tests/
    ├── conftest.py
    ├── test_auth_and_rbac.py
    ├── test_courses_and_lessons.py
    ├── test_quiz_progress_certificates.py
    └── test_recommendations_and_security.py
```

---

## Local Setup & Run Instructions

1. **Navigate to the project directory**
   ```bash
   cd edusmart
   ```
2. **Create and activate a virtual environment**
   - Windows (PowerShell):
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```
   - macOS / Linux:
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```
3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```
4. **Configure environment variables**
   ```bash
   copy .env.example .env   # On Windows
   # cp .env.example .env   # On macOS/Linux
   ```
   Update `SECRET_KEY` in `.env` with a strong random value.
5. **Run the application** (database tables and sample data initialize automatically on first run, or run `flask --app run.py init-db` / `flask --app run.py seed-db`)
   ```bash
   python run.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

---

## Running Automated Tests

```bash
pytest -v
```

---

## Local Development Demo Credentials

> **For local development and testing only.** Change or remove seeded accounts before any production deployment.

| Role | Email | Password |
| :--- | :--- | :--- |
| **Administrator** | `admin@edusmart.edu` | `Admin@123` |
| **Teacher 1** | `marcus.vance@edusmart.edu` | `Teacher@123` |
| **Teacher 2** | `elena.rostova@edusmart.edu` | `Teacher@123` |
| **Teacher 3** | `aris.thorne@edusmart.edu` | `Teacher@123` |
| **Student (Sample)** | `aarav@edusmart.edu` | `Student@123` |
| **Student (Sample)** | `sophia@edusmart.edu` | `Student@123` |
| **Student (Sample)** | `lucas@edusmart.edu` | `Student@123` |
