import os
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas

from app.database import get_db, init_db
from app.security import hash_password


def _ensure_svg_thumbnail(static_root: str, filename: str, title: str, subtitle: str, grad_start: str, grad_end: str) -> str:
    """Create a crisp SVG course thumbnail under static/img/thumbnails/ if not present."""
    thumb_dir = os.path.join(static_root, "img", "thumbnails")
    os.makedirs(thumb_dir, exist_ok=True)
    full_path = os.path.join(thumb_dir, filename)
    if not os.path.exists(full_path):
        safe_title = title.replace("&", "&amp;")[:34]
        safe_sub = subtitle.replace("&", "&amp;")[:40]
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 450">
  <defs>
    <linearGradient id="bg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{grad_start}"/>
      <stop offset="100%" stop-color="{grad_end}"/>
    </linearGradient>
  </defs>
  <rect width="800" height="450" rx="20" fill="url(#bg)"/>
  <circle cx="700" cy="80" r="120" fill="rgba(255,255,255,0.12)"/>
  <circle cx="110" cy="390" r="95" fill="rgba(255,255,255,0.10)"/>
  <rect x="48" y="54" width="146" height="34" rx="17" fill="rgba(255,255,255,0.22)"/>
  <text x="121" y="76" font-family="Segoe UI, Arial, sans-serif" font-size="14" font-weight="700" fill="#ffffff" text-anchor="middle">EDUSMART COURSE</text>
  <text x="48" y="210" font-family="Segoe UI, Arial, sans-serif" font-size="36" font-weight="800" fill="#ffffff">{safe_title}</text>
  <text x="48" y="256" font-family="Segoe UI, Arial, sans-serif" font-size="20" font-weight="500" fill="rgba(255,255,255,0.88)">{safe_sub}</text>
  <rect x="48" y="340" width="210" height="44" rx="10" fill="#ffffff"/>
  <text x="153" y="368" font-family="Segoe UI, Arial, sans-serif" font-size="16" font-weight="700" fill="{grad_start}" text-anchor="middle">Interactive Learning</text>
</svg>"""
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(svg)
    return f"img/thumbnails/{filename}"


def _ensure_sample_pdf(upload_root: str, filename: str, title: str, bullets: list[str]) -> tuple[str, int]:
    """Generate a real downloadable PDF study material in static/uploads/materials/."""
    mat_dir = os.path.join(upload_root, "materials")
    os.makedirs(mat_dir, exist_ok=True)
    full_path = os.path.join(mat_dir, filename)
    if not os.path.exists(full_path):
        c = canvas.Canvas(full_path, pagesize=A4)
        w, h = A4
        c.setFillColor(colors.HexColor("#2563eb"))
        c.rect(0, h - 75, w, 75, stroke=0, fill=1)
        c.setFillColor(colors.white)
        c.setFont("Helvetica-Bold", 18)
        c.drawString(0.75 * inch, h - 46, f"EduSmart Study Guide: {title[:48]}")

        y = h - 120
        c.setFillColor(colors.HexColor("#0f172a"))
        c.setFont("Helvetica-Bold", 14)
        c.drawString(0.75 * inch, y, "Key Learning Objectives & Notes")
        y -= 28
        c.setFont("Helvetica", 11)
        for idx, line in enumerate(bullets, start=1):
            c.setFillColor(colors.HexColor("#334155"))
            c.drawString(0.85 * inch, y, f"{idx}. {line}")
            y -= 24

        y -= 16
        c.setFillColor(colors.HexColor("#64748b"))
        c.setFont("Helvetica-Oblique", 10)
        c.drawString(0.75 * inch, y, "Prepared for EduSmart students. Review before attempting the module quiz.")
        c.showPage()
        c.save()

    size_kb = max(1, (os.path.getsize(full_path) + 1023) // 1024)
    return f"uploads/materials/{filename}", size_kb


def seed_database(app) -> bool:
    """
    Populate the SQLite database with realistic sample data if empty.
    Returns True if seeding was performed, False if data already existed.
    """
    init_db()
    db = get_db()
    existing_users = db.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
    if existing_users > 0:
        return False

    static_root = os.path.join(app.root_path, "static")
    upload_root = app.config["UPLOAD_FOLDER"]

    # 1. Users: 1 Admin, 3 Teachers, 12 Students
    admin_pw = hash_password("Admin@123")
    teacher_pw = hash_password("Teacher@123")
    student_pw = hash_password("Student@123")

    db.execute(
        "INSERT INTO users (full_name, email, password_hash, role, bio, avatar_color) VALUES (?, ?, ?, 'admin', ?, ?)",
        ("Dr. Evelyn Mercer", "admin@edusmart.edu", admin_pw, "Platform Administrator & Academic Operations Lead.", "#1d4ed8"),
    )

    teachers = [
        ("Prof. Marcus Vance", "marcus.vance@edusmart.edu", "Senior Data Scientist & Python Educator with 10+ years industry experience.", "#2563eb"),
        ("Elena Rostova", "elena.rostova@edusmart.edu", "Full-Stack Web Architect specializing in Flask, JavaScript, and API Security.", "#6366f1"),
        ("Dr. Aris Thorne", "aris.thorne@edusmart.edu", "Cloud Systems Engineer & Cybersecurity Researcher.", "#4f46e5"),
    ]
    teacher_ids = []
    for name, email, bio, color in teachers:
        cur = db.execute(
            "INSERT INTO users (full_name, email, password_hash, role, bio, avatar_color) VALUES (?, ?, ?, 'teacher', ?, ?)",
            (name, email, teacher_pw, bio, color),
        )
        teacher_ids.append(cur.lastrowid)

    students = [
        ("Aarav Sharma", "aarav@edusmart.edu", "python, machine learning, data science, pandas", "Data Science & AI,Python Programming", "Become an Applied ML Engineer", "#2563eb"),
        ("Sophia Chen", "sophia@edusmart.edu", "web development, flask, javascript, ui design", "Web Development,UI/UX Design", "Build production SaaS apps", "#7c3aed"),
        ("Liam O'Connor", "liam@edusmart.edu", "cybersecurity, cloud, linux, networking", "Cybersecurity,Cloud & DevOps", "Earn Cloud Security Specialist cert", "#0284c7"),
        ("Maya Patel", "maya@edusmart.edu", "data science, sql, analytics, python", "Data Science & AI,Python Programming", "Transition into Data Analytics", "#4f46e5"),
        ("Noah Williams", "noah@edusmart.edu", "javascript, bootstrap, html, css, frontend", "Web Development,UI/UX Design", "Master responsive frontend engineering", "#2563eb"),
        ("Chloe Dubois", "chloe@edusmart.edu", "ai, neural networks, python, statistics", "Data Science & AI", "Research deep learning foundations", "#6d28d9"),
        ("Ethan Brooks", "ethan@edusmart.edu", "devops, docker, ci/cd, automation", "Cloud & DevOps", "Automate cloud deployments", "#1d4ed8"),
        ("Zara Al-Mansoor", "zara@edusmart.edu", "security, owasp, flask, authentication", "Cybersecurity,Web Development", "Lead AppSec engineering", "#4338ca"),
        ("Lucas Silva", "lucas@edusmart.edu", "python, algorithms, backend, sqlite", "Python Programming,Web Development", "Strengthen backend architecture", "#0369a1"),
        ("Hannah Kim", "hannah@edusmart.edu", "ux, accessibility, design systems, css", "UI/UX Design", "Design inclusive educational tools", "#7c3aed"),
        ("Daniel Novak", "daniel@edusmart.edu", "python, automation, testing, pytest", "Python Programming", "Write reliable automated test suites", "#2563eb"),
        ("Priya Nair", "priya@edusmart.edu", "analytics, visualization, chartjs, sql", "Data Science & AI,Web Development", "Build interactive BI dashboards", "#4f46e5"),
    ]
    student_ids = []
    for name, email, interests, pref_cats, goal, color in students:
        cur = db.execute(
            """
            INSERT INTO users (full_name, email, password_hash, role, interests, preferred_categories, learning_goal, avatar_color)
            VALUES (?, ?, ?, 'student', ?, ?, ?, ?)
            """,
            (name, email, student_pw, interests, pref_cats, goal, color),
        )
        student_ids.append(cur.lastrowid)

    # 2. Categories (6)
    categories_data = [
        ("Data Science & AI", "data-science-ai", "Machine learning, data analytics, and intelligent systems.", "bi-cpu"),
        ("Web Development", "web-development", "Modern full-stack web engineering with Python, Flask, and JS.", "bi-code-slash"),
        ("Python Programming", "python-programming", "Core Python, clean architecture, data structures, and testing.", "bi-terminal"),
        ("Cloud & DevOps", "cloud-devops", "Cloud architecture, CI/CD pipelines, and resilient deployment.", "bi-cloud-check"),
        ("UI/UX Design", "ui-ux-design", "Human-centered design systems, accessibility, and prototyping.", "bi-palette"),
        ("Cybersecurity", "cybersecurity", "Application security, cryptography, and defensive engineering.", "bi-shield-lock"),
    ]
    cat_ids = {}
    for name, slug, desc, icon in categories_data:
        cur = db.execute(
            "INSERT INTO categories (name, slug, description, icon) VALUES (?, ?, ?, ?)",
            (name, slug, desc, icon),
        )
        cat_ids[slug] = cur.lastrowid

    # 3. Courses (9 approved + 1 pending = 10 total)
    courses_spec = [
        {
            "teacher_idx": 0,
            "cat": "python-programming",
            "title": "Python Foundations for Problem Solving",
            "slug": "python-foundations",
            "short": "Master Python syntax, data structures, functions, and clean problem solving from scratch.",
            "desc": "A structured, hands-on introduction to Python programming. You will build strong fluency with lists, dictionaries, modular functions, file handling, and automated unit tests.",
            "level": "Beginner",
            "tags": "python, fundamentals, algorithms, clean code",
            "hours": 8.0,
            "status": "approved",
            "featured": 1,
            "colors": ("#2563eb", "#6366f1"),
        },
        {
            "teacher_idx": 0,
            "cat": "data-science-ai",
            "title": "Applied Data Science with Python",
            "slug": "applied-data-science-python",
            "short": "Analyze datasets, engineer features, and build transparent predictive models in Python.",
            "desc": "Move from raw CSV files to actionable insights. Learn exploratory data analysis, statistical thinking, feature selection, and interpretable recommendation scoring.",
            "level": "Intermediate",
            "tags": "data science, python, analytics, machine learning, statistics",
            "hours": 12.5,
            "status": "approved",
            "featured": 1,
            "colors": ("#4f46e5", "#7c3aed"),
        },
        {
            "teacher_idx": 0,
            "cat": "data-science-ai",
            "title": "Machine Learning Systems & Evaluation",
            "slug": "machine-learning-systems",
            "short": "Design, evaluate, and monitor supervised and unsupervised ML pipelines in production.",
            "desc": "Explore model validation, precision-recall tradeoffs, bias mitigation, and real-world ML deployment patterns.",
            "level": "Advanced",
            "tags": "machine learning, ai, evaluation, neural networks",
            "hours": 15.0,
            "status": "approved",
            "featured": 1,
            "colors": ("#3b82f6", "#8b5cf6"),
        },
        {
            "teacher_idx": 1,
            "cat": "web-development",
            "title": "Full-Stack Web Engineering with Flask",
            "slug": "fullstack-flask-engineering",
            "short": "Build secure, database-backed web applications using Flask, SQLite, and Bootstrap 5.",
            "desc": "Learn modular Flask blueprints, relational SQLite schema design, session authentication, CSRF defense, and responsive UI integration.",
            "level": "Intermediate",
            "tags": "flask, web development, sqlite, bootstrap, backend",
            "hours": 14.0,
            "status": "approved",
            "featured": 1,
            "colors": ("#1d4ed8", "#4f46e5"),
        },
        {
            "teacher_idx": 1,
            "cat": "web-development",
            "title": "Modern Frontend with Bootstrap 5 & Chart.js",
            "slug": "modern-frontend-bootstrap-chartjs",
            "short": "Craft responsive, dark-mode-ready dashboards and interactive data visualizations.",
            "desc": "Design accessible layouts with Bootstrap 5 CSS variables, responsive sidebars, and live Chart.js analytics components.",
            "level": "Beginner",
            "tags": "frontend, bootstrap, javascript, chartjs, html, css",
            "hours": 6.5,
            "status": "approved",
            "featured": 1,
            "colors": ("#0284c7", "#6366f1"),
        },
        {
            "teacher_idx": 1,
            "cat": "ui-ux-design",
            "title": "UI/UX Design Systems for EdTech",
            "slug": "ui-ux-design-systems",
            "short": "Create cohesive typography, color hierarchy, and learner-centric interface patterns.",
            "desc": "Understand cognitive load in educational interfaces, WCAG contrast, responsive navigation, and design tokens.",
            "level": "Beginner",
            "tags": "ui, ux, design systems, accessibility, css",
            "hours": 7.0,
            "status": "approved",
            "featured": 0,
            "colors": ("#7c3aed", "#2563eb"),
        },
        {
            "teacher_idx": 2,
            "cat": "cybersecurity",
            "title": "Web Application Security & OWASP Defense",
            "slug": "web-app-security-owasp",
            "short": "Protect web apps against SQL injection, XSS, CSRF, and broken access control.",
            "desc": "Hands-on defensive engineering covering password hashing, session hardening, file upload validation, and role-based access enforcement.",
            "level": "Intermediate",
            "tags": "cybersecurity, owasp, security, authentication, csrf",
            "hours": 10.0,
            "status": "approved",
            "featured": 1,
            "colors": ("#1e40af", "#6d28d9"),
        },
        {
            "teacher_idx": 2,
            "cat": "cloud-devops",
            "title": "Cloud Architecture & CI/CD Automation",
            "slug": "cloud-architecture-cicd",
            "short": "Automate testing, environment configuration, and zero-downtime web deployments.",
            "desc": "Learn twelve-factor configuration, automated pytest pipelines, logging, health checks, and scalable cloud fundamentals.",
            "level": "Intermediate",
            "tags": "cloud, devops, automation, testing, ci/cd",
            "hours": 11.0,
            "status": "approved",
            "featured": 0,
            "colors": ("#0369a1", "#4f46e5"),
        },
        {
            "teacher_idx": 0,
            "cat": "python-programming",
            "title": "Automated Software Testing with Pytest",
            "slug": "automated-testing-pytest",
            "short": "Write reliable unit and integration tests for Python & Flask applications.",
            "desc": "Master fixtures, test isolation, boundary testing, and regression protection for production codebases.",
            "level": "Intermediate",
            "tags": "python, pytest, testing, quality, automation",
            "hours": 6.0,
            "status": "approved",
            "featured": 0,
            "colors": ("#2563eb", "#7c3aed"),
        },
        {
            "teacher_idx": 2,
            "cat": "cybersecurity",
            "title": "Zero-Trust Cloud Security Patterns",
            "slug": "zero-trust-cloud-security",
            "short": "Architect identity-aware cloud perimeters and least-privilege service meshes.",
            "desc": "Advanced security governance course currently queued for academic review.",
            "level": "Advanced",
            "tags": "cybersecurity, cloud, zero trust",
            "hours": 9.0,
            "status": "pending",
            "featured": 0,
            "colors": ("#312e81", "#2563eb"),
        },
    ]

    course_ids = []
    for spec in courses_spec:
        thumb = _ensure_svg_thumbnail(
            static_root,
            f"{spec['slug']}.svg",
            spec["title"],
            spec["level"] + " • " + spec["cat"].replace("-", " ").title(),
            spec["colors"][0],
            spec["colors"][1],
        )
        cur = db.execute(
            """
            INSERT INTO courses (
                teacher_id, category_id, title, slug, short_description, description,
                level, tags, thumbnail_path, duration_hours, status, is_featured
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                teacher_ids[spec["teacher_idx"]],
                cat_ids[spec["cat"]],
                spec["title"],
                spec["slug"],
                spec["short"],
                spec["desc"],
                spec["level"],
                spec["tags"],
                thumb,
                spec["hours"],
                spec["status"],
                spec["featured"],
            ),
        )
        course_ids.append(cur.lastrowid)

    # 4. Lessons (3 lessons per approved course) & Materials
    lesson_ids_by_course = {}
    for idx, course_id in enumerate(course_ids):
        spec = courses_spec[idx]
        lesson_templates = [
            (f"Module 1: Core Foundations of {spec['title'].split(':')[0]}", 18, 1),
            ("Module 2: Practical Implementation & Patterns", 24, 0),
            ("Module 3: Real-World Case Study & Best Practices", 22, 0),
        ]
        c_lessons = []
        for order_i, (l_title, mins, is_prev) in enumerate(lesson_templates, start=1):
            content = (
                f"Welcome to {l_title}. In this lesson we examine the core principles behind {spec['title']}, "
                f"walk through practical examples, and prepare for the module assessment.\n\n"
                f"Key Takeaways:\n"
                f"• Understand why architectural clarity matters in {spec['cat'].replace('-', ' ')}.\n"
                f"• Apply structured techniques to solve real-world problems.\n"
                f"• Complete the downloadable study guide and practice questions."
            )
            cur = db.execute(
                """
                INSERT INTO lessons (course_id, title, description, content, video_url, video_type, duration_minutes, order_index, is_preview)
                VALUES (?, ?, ?, ?, ?, 'url', ?, ?, ?)
                """,
                (
                    course_id,
                    l_title,
                    f"Structured walkthrough for {spec['title']} (Part {order_i}).",
                    content,
                    "",
                    mins,
                    order_i,
                    is_prev,
                ),
            )
            c_lessons.append(cur.lastrowid)
        lesson_ids_by_course[course_id] = c_lessons

        pdf_rel, pdf_kb = _ensure_sample_pdf(
            upload_root,
            f"guide_{spec['slug']}.pdf",
            spec["title"],
            [
                f"Core concepts and terminology in {spec['title']}.",
                "Step-by-step checklists and architecture patterns.",
                "Common pitfalls and verification strategies.",
                "Preparation notes for the end-of-course quiz.",
            ],
        )
        db.execute(
            """
            INSERT INTO materials (course_id, lesson_id, title, description, file_path, file_type, file_size_kb, uploaded_by)
            VALUES (?, ?, ?, ?, ?, 'pdf', ?, ?)
            """,
            (
                course_id,
                c_lessons[0],
                f"{spec['title']} — Complete Study Notes (PDF)",
                "Comprehensive summary notes and key formulas for quick revision.",
                pdf_rel,
                pdf_kb,
                teacher_ids[spec["teacher_idx"]],
            ),
        )

    # 5. Quizzes & MCQ Questions (1 quiz for each of the 9 approved courses)
    quiz_questions_bank = [
        [
            ("Which Python data structure stores unique unordered elements?", "List", "Tuple", "Set", "Dictionary", "C", "A set guarantees uniqueness of elements."),
            ("What does 'def' keyword define in Python?", "A class", "A function", "A module", "A loop", "B", "'def' is used to define a function."),
            ("Which built-in function returns the number of items in a list?", "count()", "size()", "len()", "length()", "C", "len() returns the length of a sequence or collection."),
            ("What is the time complexity of looking up a key in a Python dictionary on average?", "O(1)", "O(n)", "O(log n)", "O(n^2)", "A", "Hash tables provide average constant-time O(1) lookup."),
        ],
        [
            ("Which metric is most appropriate for imbalanced binary classification?", "Accuracy alone", "F1-Score / PR-AUC", "Mean Squared Error", "R-Squared", "B", "F1-score balances precision and recall on imbalanced datasets."),
            ("What is the primary purpose of splitting data into training and test sets?", "Speed up disk I/O", "Evaluate generalization on unseen data", "Increase dataset size", "Remove missing values", "B", "Testing on unseen data measures real-world generalization."),
            ("Which technique prevents overfitting by averaging multiple decision trees?", "Random Forest", "Single Deep Tree", "Linear Extrapolation", "K-Means", "A", "Random Forests reduce variance via ensemble bagging."),
            ("In recommendation systems, combining user history with item metadata is called:", "Cold booting", "Hybrid recommendation", "Over-sampling", "Gradient clipping", "B", "Hybrid engines combine collaborative and content signals."),
        ],
        [
            ("What does cross-validation help verify?", "Database schema", "Consistent model performance across folds", "CSS responsiveness", "Token expiration", "B", "K-fold cross-validation checks stability across subsets."),
            ("Which problem occurs when a model memorizes training noise?", "Underfitting", "Overfitting", "Normalization", "Quantization", "B", "Overfitting captures noise rather than underlying signal."),
            ("What is precision?", "TP / (TP + FP)", "TP / (TP + FN)", "TN / (TN + FP)", "(TP + TN) / Total", "A", "Precision measures the accuracy of positive predictions."),
            ("Why log feature drift in production ML?", "To compress images", "To detect shifts in input distributions", "To skip unit tests", "To disable caching", "B", "Data drift degrades model accuracy over time."),
        ],
        [
            ("In Flask, what is a Blueprint used for?", "Database encryption", "Organizing routes and views into modular components", "Compiling CSS", "Generating SSL certificates", "B", "Blueprints modularize Flask applications cleanly."),
            ("Which HTTP status code indicates unauthorized access when a user lacks permission?", "200", "302", "403", "404", "C", "403 Forbidden indicates the user lacks role permission."),
            ("How do you prevent SQL injection in SQLite queries?", "String concatenation", "Parameterized queries with ? placeholders", "Base64 encoding", "Using GET requests", "B", "Parameterized queries separate SQL structure from user data."),
            ("Why store session cookies with HttpOnly=True?", "Faster rendering", "Prevents client-side JavaScript from reading the session cookie", "Enables dark mode", "Compresses HTML", "B", "HttpOnly mitigates session theft via XSS."),
        ],
        [
            ("Which Bootstrap 5 class creates a responsive horizontal flex layout?", "d-block", "d-flex", "text-center", "p-0", "B", "d-flex applies display: flex."),
            ("What does Chart.js render charts onto?", "SVG tables", "<canvas> HTML elements", "Flash objects", "PDF iframes", "B", "Chart.js renders high-performance charts on HTML5 canvas."),
            ("Which CSS feature makes switching light and dark themes clean?", "CSS Custom Properties (Variables)", "HTML <font> tags", "Inline styles only", "Table layouts", "A", "CSS variables allow dynamic theme overrides."),
            ("What Bootstrap breakpoint targets medium screens (>=768px)?", "sm", "md", "xs", "xxs", "B", "md applies at 768px and above."),
        ],
        [
            ("What is the minimum WCAG AA contrast ratio for normal body text?", "1.5:1", "2.5:1", "4.5:1", "10:1", "C", "WCAG AA requires at least 4.5:1 for normal text."),
            ("Why use consistent spacing scales (e.g., 4px/8px grid)?", "Reduces CSS file size to zero", "Creates visual rhythm and predictability", "Disables mobile scroll", "Hides navigation", "B", "Consistent spacing improves readability and hierarchy."),
            ("Which element improves keyboard accessibility for primary actions?", "Clickable <div>", "Native <button> with clear focus ring", "Hidden <span>", "Disabled link", "B", "Native buttons support keyboard activation and screen readers."),
            ("What reduces cognitive load on a student dashboard?", "Clear visual hierarchy and progressive disclosure", "20 blinking banners", "Uncategorized tables", "Tiny low-contrast fonts", "A", "Clear hierarchy lets learners focus on next actions."),
        ],
        [
            ("Which mechanism protects state-changing POST forms from cross-site request forgery?", "CSRF tokens", "HTML comments", "Bigger fonts", "URL shorteners", "A", "Anti-CSRF tokens verify requests originate from the app."),
            ("Why should passwords be hashed with a salted algorithm like PBKDF2 or Argon2?", "Faster plain-text search", "Protects against rainbow tables and brute force", "Allows emailing passwords", "Reduces DB size", "B", "Salted slow hashes make credential cracking impractical."),
            ("What must be validated before saving an uploaded file?", "Only client-side JS check", "Filename sanitization, allowed extensions, and max file size", "User's favorite color", "Browser zoom level", "B", "Server-side validation prevents malicious uploads."),
            ("What is the principle of least privilege?", "Grant everyone admin", "Users receive only the permissions required for their role", "Disable authentication", "Share one account", "B", "Least privilege limits blast radius and unauthorized actions."),
        ],
        [
            ("Where should secret keys and database paths be configured?", "Hardcoded in git", "Environment variables (.env)", "HTML meta tags", "CSS comments", "B", "Environment-based config keeps secrets out of source control."),
            ("What is the benefit of automated CI tests on Pull Requests?", "Slows down teams", "Catches regressions before merging to main", "Deletes SQLite files", "Skips code review", "B", "CI keeps the main branch stable."),
            ("Why maintain a .env.example file?", "To expose production secrets", "To document required config keys safely without secrets", "To install Python", "To render charts", "B", ".env.example documents config structure safely."),
            ("What is a health check endpoint used for?", "Styling buttons", "Monitoring application availability", "Hashing passwords", "Sending emails", "B", "Health checks verify the service is responsive."),
        ],
        [
            ("In pytest, what is a fixture used for?", "Styling HTML", "Providing reusable test setup and teardown", "Deploying to AWS", "Encrypting PDFs", "B", "Fixtures supply clean, isolated dependencies to tests."),
            ("Why use an isolated in-memory or temp database during tests?", "To overwrite production data", "To keep tests deterministic and non-destructive", "To skip assertions", "To disable SQLite", "B", "Isolated DBs ensure repeatable, safe test runs."),
            ("What does HTTP 302 or 200 test in Flask routes?", "Response status behavior for redirects vs rendered pages", "CPU temperature", "Disk speed", "Monitor resolution", "A", "Status code assertions verify routing and auth guards."),
            ("Which assertion confirms role-based authorization blocks a student from admin routes?", "assert response.status_code == 403", "assert True", "assert response.status_code == 500", "print(response)", "A", "403 Forbidden verifies authorization enforcement."),
        ],
    ]

    quiz_ids = {}
    for c_idx in range(9):  # Approved courses
        course_id = course_ids[c_idx]
        spec = courses_spec[c_idx]
        cur = db.execute(
            """
            INSERT INTO quizzes (course_id, title, description, quiz_type, time_limit_minutes, passing_percentage, max_attempts, is_published)
            VALUES (?, ?, ?, ?, ?, 60.0, 3, 1)
            """,
            (
                course_id,
                f"{spec['title']} — Mastery Assessment",
                "Timed multiple-choice evaluation covering all course modules.",
                "exam" if c_idx % 3 == 0 else "quiz",
                15,
            ),
        )
        q_id = cur.lastrowid
        quiz_ids[course_id] = q_id
        for q_order, (q_text, oa, ob, oc, od, corr, expl) in enumerate(quiz_questions_bank[c_idx], start=1):
            db.execute(
                """
                INSERT INTO questions (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option, marks, explanation, order_index)
                VALUES (?, ?, ?, ?, ?, ?, ?, 5, ?, ?)
                """,
                (q_id, q_text, oa, ob, oc, od, corr, expl, q_order),
            )

    # 6. Enrollments, Progress, Quiz Attempts, Reviews, Discussions, Notifications, Certificates
    # Seed realistic enrollments across students & courses
    sample_enrollments = [
        # Aarav (student 0): completed course 0 (Python Foundations), active in course 1 (Applied Data Science)
        (0, 0, "completed", 100.0),
        (0, 1, "active", 66.7),
        # Sophia (student 1): completed course 4 (Modern Frontend), active in course 3 (Flask)
        (1, 4, "completed", 100.0),
        (1, 3, "active", 33.3),
        # Liam (student 2): active in course 6 (Web App Security) and 7 (Cloud)
        (2, 6, "active", 66.7),
        (2, 7, "active", 33.3),
        # Maya (student 3)
        (3, 0, "completed", 100.0),
        (3, 1, "active", 33.3),
        # Noah (student 4)
        (4, 4, "active", 66.7),
        (4, 5, "completed", 100.0),
        # Chloe (student 5)
        (5, 1, "completed", 100.0),
        (5, 2, "active", 33.3),
        # Ethan (student 6)
        (6, 7, "completed", 100.0),
        # Zara (student 7)
        (7, 6, "completed", 100.0),
        (7, 3, "active", 66.7),
        # Lucas (student 8)
        (8, 0, "active", 66.7),
        (8, 3, "active", 33.3),
        # Hannah (student 9)
        (9, 5, "completed", 100.0),
        # Daniel (student 10)
        (10, 8, "completed", 100.0),
        # Priya (student 11)
        (11, 1, "active", 66.7),
        (11, 4, "active", 33.3),
    ]

    for s_idx, c_idx, status, pct in sample_enrollments:
        s_id = student_ids[s_idx]
        c_id = course_ids[c_idx]
        completed_at = "datetime('now', '-2 days')" if status == "completed" else None
        if completed_at:
            db.execute(
                "INSERT INTO enrollments (student_id, course_id, status, progress_percent, completed_at) VALUES (?, ?, ?, ?, datetime('now', '-2 days'))",
                (s_id, c_id, status, pct),
            )
        else:
            db.execute(
                "INSERT INTO enrollments (student_id, course_id, status, progress_percent) VALUES (?, ?, ?, ?)",
                (s_id, c_id, status, pct),
            )

        c_lessons = lesson_ids_by_course[c_id]
        num_done = len(c_lessons) if pct >= 99 else (2 if pct >= 60 else 1)
        for l_id in c_lessons[:num_done]:
            db.execute(
                "INSERT INTO progress (student_id, course_id, lesson_id, is_completed, completed_at) VALUES (?, ?, ?, 1, datetime('now', '-1 days'))",
                (s_id, c_id, l_id),
            )

    # Seed quiz attempts with real answers
    attempt_specs = [
        (0, 0, 4, 210),   # Aarav on Python Foundations: 4/4 = 100%
        (0, 1, 3, 340),   # Aarav on Data Science: 3/4 = 75%
        (1, 4, 4, 195),   # Sophia on Frontend: 100%
        (2, 6, 3, 280),   # Liam on OWASP: 75%
        (3, 0, 3, 250),   # Maya on Python: 75%
        (4, 5, 4, 180),   # Noah on UI/UX: 100%
        (5, 1, 4, 240),   # Chloe on Data Science: 100%
        (6, 7, 3, 310),   # Ethan on Cloud: 75%
        (7, 6, 4, 220),   # Zara on OWASP: 100%
        (8, 0, 2, 400),   # Lucas on Python: 50% (needs review)
        (9, 5, 4, 190),   # Hannah on UI/UX: 100%
        (10, 8, 4, 205),  # Daniel on Pytest: 100%
    ]
    for s_idx, c_idx, num_correct, secs in attempt_specs:
        s_id = student_ids[s_idx]
        q_id = quiz_ids[course_ids[c_idx]]
        qs = db.execute("SELECT * FROM questions WHERE quiz_id = ? ORDER BY order_index", (q_id,)).fetchall()
        total_m = sum(q["marks"] for q in qs)
        earned_m = sum(q["marks"] for q in qs[:num_correct])
        pct = round((earned_m / total_m) * 100.0, 1)
        passed = 1 if pct >= 60.0 else 0
        cur = db.execute(
            """
            INSERT INTO quiz_attempts (quiz_id, student_id, status, score, total_marks, percentage, passed, submitted_at, time_taken_seconds)
            VALUES (?, ?, 'submitted', ?, ?, ?, ?, datetime('now', '-1 days'), ?)
            """,
            (q_id, s_id, earned_m, total_m, pct, passed, secs),
        )
        att_id = cur.lastrowid
        for idx_q, q in enumerate(qs):
            is_right = 1 if idx_q < num_correct else 0
            wrong_opt = "A" if q["correct_option"] != "A" else "B"
            sel = q["correct_option"] if is_right else wrong_opt
            db.execute(
                "INSERT INTO quiz_answers (attempt_id, question_id, selected_option, is_correct, marks_awarded) VALUES (?, ?, ?, ?, ?)",
                (att_id, q["id"], sel, is_right, q["marks"] if is_right else 0),
            )

    # Seed Reviews
    reviews_data = [
        (0, 0, 5, "Crystal-clear Python fundamentals with practical exercises that immediately clicked."),
        (3, 0, 5, "Best structured beginner Python course I have taken."),
        (5, 1, 5, "Loved how the data science concepts connect directly to real evaluation metrics."),
        (1, 4, 5, "The Bootstrap 5 and Chart.js dashboard project was super practical!"),
        (7, 6, 5, "Essential OWASP security walkthroughs every web engineer should master."),
        (6, 7, 4, "Solid DevOps automation patterns and clear configuration practices."),
        (9, 5, 5, "Great coverage of accessibility and modern EdTech design systems."),
        (10, 8, 5, "Pytest fixtures finally make complete sense."),
    ]
    for s_idx, c_idx, rating, comment in reviews_data:
        db.execute(
            "INSERT INTO reviews (course_id, student_id, rating, comment) VALUES (?, ?, ?, ?)",
            (course_ids[c_idx], student_ids[s_idx], rating, comment),
        )

    # Seed Discussions (Parent questions + teacher replies)
    d1 = db.execute(
        "INSERT INTO discussions (course_id, user_id, title, content) VALUES (?, ?, ?, ?)",
        (course_ids[1], student_ids[0], "When should we prefer F1-score over accuracy?", "In Module 2, what threshold of class imbalance makes accuracy misleading?"),
    ).lastrowid
    db.execute(
        "INSERT INTO discussions (course_id, user_id, parent_id, content) VALUES (?, ?, ?, ?)",
        (course_ids[1], teacher_ids[0], d1, "Great question, Aarav! Whenever the minority class is under 20% of samples (e.g., fraud or churn), always evaluate Precision, Recall, and F1-score alongside PR-AUC."),
    )
    d2 = db.execute(
        "INSERT INTO discussions (course_id, user_id, title, content) VALUES (?, ?, ?, ?)",
        (course_ids[3], student_ids[1], "Best way to organize SQLite connections in Flask?", "Should we open a connection per request using flask.g?"),
    ).lastrowid
    db.execute(
        "INSERT INTO discussions (course_id, user_id, parent_id, content) VALUES (?, ?, ?, ?)",
        (course_ids[3], teacher_ids[1], d2, "Yes! Storing the connection on `flask.g` and closing it via `@app.teardown_appcontext` ensures clean lifecycle management per request."),
    )

    # Seed Notifications
    db.execute(
        "INSERT INTO notifications (user_id, title, message, category, link) VALUES (?, ?, ?, 'success', ?)",
        (student_ids[0], "Welcome to EduSmart!", "Your personalized AI learning recommendations are ready on your dashboard.", "/student/dashboard"),
    )
    db.execute(
        "INSERT INTO notifications (user_id, title, message, category, link) VALUES (?, ?, ?, 'info', ?)",
        (student_ids[0], "Certificate Unlocked", "Your certificate for Python Foundations for Problem Solving is available.", "/student/certificates"),
    )
    db.execute(
        "INSERT INTO notifications (user_id, title, message, category, link) VALUES (?, ?, ?, 'info', ?)",
        (teacher_ids[0], "New Student Discussion", "Aarav Sharma posted a question in Applied Data Science with Python.", f"/courses/{course_ids[1]}"),
    )

    # Seed Activity Logs
    activities = [
        (student_ids[0], "course_completed", "Completed Python Foundations for Problem Solving (100%)"),
        (student_ids[1], "course_completed", "Completed Modern Frontend with Bootstrap 5 & Chart.js (100%)"),
        (teacher_ids[2], "course_submitted", "Submitted 'Zero-Trust Cloud Security Patterns' for admin approval"),
        (student_ids[7], "quiz_submitted", "Scored 100% on Web Application Security & OWASP Defense"),
    ]
    for uid, act, details in activities:
        db.execute("INSERT INTO activity_logs (user_id, action, details) VALUES (?, ?, ?)", (uid, act, details))

    db.commit()
    return True
