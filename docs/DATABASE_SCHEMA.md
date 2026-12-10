# EduSmart SQLite Database Schema

SQLite foreign keys (`PRAGMA foreign_keys = ON`) are enforced on every request connection in `app/database.py`.

## Core Tables
- `users`: Students, teachers, and administrators (`role` CHECK constraint, unique `email`)
- `categories`, `courses`, `lessons`, `materials`: Curriculum and downloadable study guides
- `enrollments`, `progress`: Student registrations and per-lesson completion tracking
- `quizzes`, `questions`, `quiz_attempts`, `quiz_answers`: Timed MCQ assessments and scoring
- `reviews`, `discussions`, `notifications`, `certificates`, `activity_logs`: Community, alerts, PDFs, and audit stream
