# EduSmart – 100 Meaningful GitHub Pull Requests Roadmap

Each Pull Request below represents an independent, meaningful feature, enhancement, test suite, security hardening, or documentation improvement across 10 structured phases while keeping `main` stable.

---

## Phase 1: Project Setup and Configuration (PR 1 – 10)
- **PR 1**: `chore/init-repo-structure` — Initialize modular Flask project layout, `.gitignore`, and `.env.example`.
- **PR 2**: `chore/dependencies-and-config` — Add `requirements.txt` and environment-based `Config` classes (`Development`, `Testing`, `Production`).
- **PR 3**: `feat/app-factory-bootstrap` — Implement Flask `create_app()` factory and `run.py` entrypoint.
- **PR 4**: `feat/sqlite-connection-manager` — Add request-scoped SQLite connection management with foreign-key enforcement.
- **PR 5**: `feat/db-schema-users-courses` — Create core `users`, `categories`, `courses`, `lessons`, and `enrollments` tables.
- **PR 6**: `feat/db-schema-assessments-social` — Add `materials`, `quizzes`, `questions`, `quiz_attempts`, `quiz_answers`, `progress`, `reviews`, `discussions`, `notifications`, and `certificates` tables.
- **PR 7**: `feat/db-cli-commands` — Add `flask init-db` and `flask seed-db` CLI commands.
- **PR 8**: `feat/seed-sample-dataset` — Implement realistic seed script (1 admin, 3 teachers, 12 students, 6 categories, 10 courses).
- **PR 9**: `feat/seed-assets-svg-pdf` — Add automated SVG course thumbnail and ReportLab PDF study-guide generation for seeded courses.
- **PR 10**: `feat/error-handlers-pages` — Add custom `403`, `404`, `413`, and `500` error templates and handlers.

## Phase 2: Frontend and Landing Page (PR 11 – 20)
- **PR 11**: `feat/base-template-navbar` — Build responsive Bootstrap 5 `base.html` navigation bar and footer.
- **PR 12**: `style/blue-purple-design-system` — Create EduSmart blue/white/light-purple theme variables and card components in `style.css`.
- **PR 13**: `feat/light-dark-theme-toggle` — Implement persistent Light/Dark mode toggle in `main.js`.
- **PR 14**: `feat/dashboard-sidebar-shell` — Build responsive `dashboard_base.html` sidebar layout for all roles.
- **PR 15**: `feat/landing-hero-search` — Implement landing page hero section and live course search bar.
- **PR 16**: `feat/landing-stats-categories` — Connect platform statistics and category cards to live SQLite counts.
- **PR 17**: `feat/landing-popular-courses` — Render top-enrolled popular courses with ratings and thumbnails.
- **PR 18**: `feat/landing-testimonials-cta` — Display verified student reviews as testimonials and call-to-action banner.
- **PR 19**: `feat/catalog-search-filters` — Implement `/courses` catalog with keyword search, category, level, and sort filters.
- **PR 20**: `feat/course-detail-page` — Build public course detail page with curriculum, material summary, and reviews.

## Phase 3: Authentication and Authorization (PR 21 – 30)
- **PR 21**: `feat/password-hashing-utils` — Implement PBKDF2-SHA256 password hashing and verification utilities.
- **PR 22**: `feat/csrf-protection-middleware` — Add per-session CSRF token generation and global `before_request` validation.
- **PR 23**: `feat/session-hardening` — Configure `HttpOnly`, `SameSite=Lax`, and session lifetime security settings.
- **PR 24**: `feat/user-registration` — Implement Student & Teacher registration with email, password complexity, and interest capture.
- **PR 25**: `feat/user-login-logout` — Implement login with session rotation and POST-only CSRF-protected logout.
- **PR 26**: `feat/rbac-decorators` — Add `login_required` and `role_required` decorators returning `403` on unauthorized access.
- **PR 27**: `feat/account-active-enforcement` — Enforce `is_active` check on login and request loading.
- **PR 28**: `feat/user-profile-management` — Build profile page for editing bio, interests, preferred categories, and avatar color.
- **PR 29**: `feat/password-change-flow` — Add authenticated password update workflow with current-password verification.
- **PR 30**: `test/auth-and-rbac-suite` — Add pytest coverage for registration, login, logout, and role access boundaries.

## Phase 4: Student Dashboard and Profile (PR 31 – 40)
- **PR 31**: `feat/student-dashboard-metrics` — Implement Student dashboard KPI cards backed by real DB queries.
- **PR 32**: `feat/student-my-courses` — Add enrolled courses overview page with progress bars and status badges.
- **PR 33**: `feat/student-progress-chart` — Integrate Chart.js bar chart for course completion percentages.
- **PR 34**: `feat/student-quiz-trend-chart` — Add Chart.js line chart for recent quiz performance trends.
- **PR 35**: `feat/student-notifications-panel` — Surface recent unread alerts on the student dashboard.
- **PR 36**: `feat/notification-center-routes` — Build `/notifications` center with mark-read and mark-all-read actions.
- **PR 37**: `feat/unread-notification-api` — Add JSON endpoint `/notifications/api/unread-count` and navbar badge.
- **PR 38**: `feat/profile-ai-interest-tuning` — Link profile category checkboxes and interests directly to recommender signals.
- **PR 39**: `feat/student-review-submission` — Allow enrolled students to submit and update 1–5 star course reviews.
- **PR 40**: `style/student-dashboard-responsive` — Polish tablet and mobile card layouts on student views.

## Phase 5: Course Management and Enrollment (PR 41 – 50)
- **PR 41**: `feat/teacher-course-creation` — Implement teacher course creation form with unique slug generation.
- **PR 42**: `feat/course-thumbnail-upload` — Add secure thumbnail image upload validation (extensions & size limits).
- **PR 43**: `feat/teacher-course-editing` — Allow instructors to update course metadata, tags, and thumbnails.
- **PR 44**: `feat/teacher-courses-listing` — Build instructor course management overview with lesson/enrollment counts.
- **PR 45**: `feat/student-course-enrollment` — Implement POST `/student/enroll/<course_id>` with duplicate enrollment guard.
- **PR 46**: `feat/enrollment-notifications` — Notify both student and instructor upon new course enrollment.
- **PR 47**: `feat/admin-course-approval-queue` — Enable admin approval/rejection workflow with revision feedback.
- **PR 48**: `feat/course-visibility-guards` — Restrict catalog visibility to approved courses (plus owner/admin preview).
- **PR 49**: `feat/admin-category-management` — Build admin interface to create and list course categories.
- **PR 50**: `test/course-enrollment-suite` — Add pytest tests for course creation, approval workflow, and student enrollment.

## Phase 6: Learning Materials and Video Lessons (PR 51 – 60)
- **PR 51**: `feat/teacher-add-lessons` — Implement adding ordered lessons with duration, notes, and video URLs.
- **PR 52**: `feat/lesson-video-upload` — Support secure local MP4/WebM/OGG video uploads for lessons.
- **PR 53**: `feat/teacher-delete-lessons` — Add ownership-checked lesson deletion route.
- **PR 54**: `feat/teacher-upload-materials` — Implement secure PDF/DOCX/PPTX/TXT study material uploads with size tracking.
- **PR 55**: `feat/teacher-delete-materials` — Allow instructors to remove outdated study materials.
- **PR 56**: `feat/student-learning-workspace` — Build `/student/learn/<course_id>` workspace with lesson sidebar.
- **PR 57**: `feat/html5-video-and-embed-player` — Support HTML5 video playback and embedded URLs inside the lesson player.
- **PR 58**: `feat/secure-material-downloads` — Enforce enrollment/ownership authorization on `/student/materials/<id>/download`.
- **PR 59**: `feat/lesson-access-guards` — Block unenrolled students from accessing private lesson workspaces.
- **PR 60**: `test/lessons-and-materials-suite` — Test lesson creation, enrollment gating, and file extension security validation.

## Phase 7: Quiz and Examination System (PR 61 – 70)
- **PR 61**: `feat/teacher-create-quiz` — Allow teachers to create timed quizzes and exams with passing thresholds.
- **PR 62**: `feat/teacher-mcq-builder` — Build 4-option MCQ question builder with marks and answer explanations.
- **PR 63**: `feat/teacher-question-management` — Support deleting and ordering quiz questions.
- **PR 64**: `feat/quiz-attempt-lifecycle` — Implement `start_or_resume_attempt` with `max_attempts` enforcement.
- **PR 65**: `feat/timed-quiz-runner-ui` — Build interactive quiz runner with live countdown timer and auto-submission.
- **PR 66**: `feat/quiz-question-navigation` — Add Next/Previous slide controls and clickable question status pills.
- **PR 67**: `feat/automatic-quiz-evaluation` — Implement server-side grading, percentage calculation, and pass/fail status.
- **PR 68**: `feat/duplicate-submission-guard` — Prevent double evaluation or tampering with already-submitted attempts.
- **PR 69**: `feat/quiz-result-and-history` — Display per-question answer breakdown and Chart.js quiz history trend.
- **PR 70**: `test/quiz-evaluation-suite` — Test automatic grading, answer storage, and duplicate-submission prevention.

## Phase 8: AI Recommendations and Progress Tracking (PR 71 – 80)
- **PR 71**: `feat/lesson-completion-toggle` — Implement toggling lesson completion in `progress` table.
- **PR 72**: `feat/course-progress-recalculation` — Auto-recalculate `enrollments.progress_percent` and `completed` status.
- **PR 73**: `feat/recommender-profile-signals` — Score candidate courses by student interests and preferred categories.
- **PR 74**: `feat/recommender-history-progression` — Boost next difficulty level courses based on completed courses & lesson history.
- **PR 75**: `feat/recommender-quiz-readiness` — Adapt difficulty recommendations using student quiz performance averages.
- **PR 76**: `feat/recommender-ratings-explanations` — Incorporate course ratings and generate transparent "Why recommended" explanations.
- **PR 77**: `feat/certificate-unlock-trigger` — Auto-unlock certificate eligibility and notify students at 100% completion.
- **PR 78**: `feat/reportlab-certificate-generator` — Render landscape PDF completion certificates with ReportLab.
- **PR 79**: `feat/student-certificates-portal` — Build `/student/certificates` gallery and secure PDF download endpoint.
- **PR 80**: `test/progress-recommender-certs` — Add tests for 100% progress completion, AI ranking, and PDF certificate generation.

## Phase 9: Teacher, Admin and Discussion Modules (PR 81 – 90)
- **PR 81**: `feat/teacher-dashboard-charts` — Add Chart.js enrollment and average completion chart for teachers.
- **PR 82**: `feat/teacher-student-tracker` — Build `/teacher/students` view showing learner progress and quiz scores.
- **PR 83**: `feat/course-discussion-threads` — Implement threaded Q&A discussions inside course detail pages.
- **PR 84**: `feat/discussion-reply-notifications` — Notify instructors and thread authors when new replies arrive.
- **PR 85**: `feat/discussion-resolve-and-flag` — Allow teachers to resolve threads and users to flag inappropriate posts.
- **PR 86**: `feat/admin-dashboard-overview` — Build Admin dashboard with live KPIs, category chart, and pending queue.
- **PR 87**: `feat/admin-user-management` — Add Admin user listing, role filters, and account activate/deactivate controls.
- **PR 88**: `feat/admin-enrollment-audit` — Build `/admin/enrollments` platform-wide enrollment ledger.
- **PR 89**: `feat/admin-content-moderation` — Implement `/admin/moderation` to hide or restore flagged discussions & reviews.
- **PR 90**: `feat/admin-activity-monitoring` — Surface `activity_logs` stream on the Administrator dashboard.

## Phase 10: Testing, Security, Analytics, Documentation and Deployment (PR 91 – 100)
- **PR 91**: `feat/admin-analytics-dashboard` — Add pass/fail doughnut chart and top-courses table on `/admin/analytics`.
- **PR 92**: `feat/admin-pdf-executive-report` — Implement ReportLab PDF platform analytics report export.
- **PR 93**: `security/upload-and-path-hardening` — Audit `secure_filename`, allowed extensions, and static upload isolation.
- **PR 94**: `security/csrf-and-sql-audit` — Verify CSRF protection on all state-changing endpoints and parameterized SQLite queries.
- **PR 95**: `test/security-and-admin-suite` — Add tests for CSRF rejection, invalid file upload blocking, and admin PDF export.
- **PR 96**: `refactor/shared-helpers-cleanup` — Consolidate utility functions and remove duplicate template/route logic.
- **PR 97**: `docs/readme-setup-and-demo` — Write comprehensive `README.md` with local setup and demo credentials.
- **PR 98**: `docs/100-pr-roadmap` — Document the 10-phase, 100-PR GitHub contribution roadmap.
- **PR 99**: `chore/production-env-readiness` — Finalize `ProductionConfig`, `.env.example`, and cookie security flags.
- **PR 100**: `release/v1.0.0-edusmart` — Final regression test verification and v1.0.0 release preparation.
