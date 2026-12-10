# EduSmart Online Quiz & Examination System

- **Start / Resume:** `start_or_resume_attempt()` resumes an active `in_progress` attempt or creates a new one while enforcing `max_attempts`.
- **Timed UI:** `app/templates/quiz/take.html` runs a client-side countdown timer and auto-submits at `00:00`.
- **Automatic Evaluation:** `evaluate_and_submit_attempt()` grades 4-option MCQs server-side, records `quiz_answers`, prevents double submissions, and sends an in-app notification.
