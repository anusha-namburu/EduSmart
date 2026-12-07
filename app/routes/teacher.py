from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for
from app.database import get_db
from app.security import role_required, save_uploaded_file
from app.utils import create_notification, log_activity, safe_int, unique_course_slug

teacher_bp = Blueprint("teacher", __name__, url_prefix="/teacher")


def _get_teacher_course_or_404(course_id: int):
    db = get_db()
    course = db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if not course:
        abort(404)
    if course["teacher_id"] != g.current_user["id"]:
        abort(403)
    return course


@teacher_bp.route("/dashboard")
@role_required("teacher")
def dashboard():
    """Teacher dashboard with course metrics, enrolled students, and quiz performance charts."""
    db = get_db()
    tid = g.current_user["id"]

    courses = db.execute(
        """
        SELECT c.*, cat.name AS category_name,
               COUNT(DISTINCT e.id) AS enrollment_count,
               COALESCE(AVG(e.progress_percent), 0) AS avg_progress,
               (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS lesson_count,
               (SELECT COUNT(*) FROM quizzes q WHERE q.course_id = c.id) AS quiz_count
        FROM courses c
        JOIN categories cat ON cat.id = c.category_id
        LEFT JOIN enrollments e ON e.course_id = c.id
        WHERE c.teacher_id = ?
        GROUP BY c.id
        ORDER BY c.created_at DESC
        """,
        (tid,),
    ).fetchall()

    total_students = db.execute(
        """
        SELECT COUNT(DISTINCT e.student_id) AS cnt
        FROM enrollments e
        JOIN courses c ON c.id = e.course_id
        WHERE c.teacher_id = ?
        """,
        (tid,),
    ).fetchone()["cnt"]

    avg_quiz_row = db.execute(
        """
        SELECT COALESCE(AVG(qa.percentage), 0) AS avg_pct
        FROM quiz_attempts qa
        JOIN quizzes q ON q.id = qa.quiz_id
        JOIN courses c ON c.id = q.course_id
        WHERE c.teacher_id = ? AND qa.status = 'submitted'
        """,
        (tid,),
    ).fetchone()

    pending_discussions = db.execute(
        """
        SELECT d.*, c.title AS course_title, u.full_name AS student_name
        FROM discussions d
        JOIN courses c ON c.id = d.course_id
        JOIN users u ON u.id = d.user_id
        WHERE c.teacher_id = ? AND d.parent_id IS NULL AND d.is_resolved = 0 AND d.is_visible = 1
        ORDER BY d.created_at DESC
        LIMIT 5
        """,
        (tid,),
    ).fetchall()

    course_chart = {
        "labels": [c["title"][:22] for c in courses[:6]],
        "enrollments": [c["enrollment_count"] for c in courses[:6]],
        "progress": [round(float(c["avg_progress"] or 0), 1) for c in courses[:6]],
    }

    return render_template(
        "teacher/dashboard.html",
        courses=courses,
        pending_discussions=pending_discussions,
        stats={
            "total_courses": len(courses),
            "approved_courses": sum(1 for c in courses if c["status"] == "approved"),
            "total_students": total_students,
            "avg_quiz_score": round(float(avg_quiz_row["avg_pct"] or 0), 1),
        },
        course_chart=course_chart,
    )


@teacher_bp.route("/courses")
@role_required("teacher")
def courses():
    """List all courses created by the current teacher."""
    db = get_db()
    courses_list = db.execute(
        """
        SELECT c.*, cat.name AS category_name,
               COUNT(DISTINCT e.id) AS enrollment_count,
               (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS lesson_count,
               (SELECT COUNT(*) FROM quizzes q WHERE q.course_id = c.id) AS quiz_count
        FROM courses c
        JOIN categories cat ON cat.id = c.category_id
        LEFT JOIN enrollments e ON e.course_id = c.id
        WHERE c.teacher_id = ?
        GROUP BY c.id
        ORDER BY c.created_at DESC
        """,
        (g.current_user["id"],),
    ).fetchall()
    return render_template("teacher/courses.html", courses=courses_list)


@teacher_bp.route("/courses/new", methods=["GET", "POST"])
@role_required("teacher")
def create_course():
    """Create a new course (submitted for admin approval)."""
    db = get_db()
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        short_description = (request.form.get("short_description") or "").strip()
        description = (request.form.get("description") or "").strip()
        category_id = safe_int(request.form.get("category_id"))
        level = (request.form.get("level") or "Beginner").strip()
        tags = (request.form.get("tags") or "").strip()
        try:
            duration_hours = max(0.5, float(request.form.get("duration_hours") or 4.0))
        except ValueError:
            duration_hours = 4.0

        if len(title) < 4 or len(short_description) < 10 or len(description) < 15:
            flash("Please provide a descriptive course title, summary, and full description.", "danger")
            return render_template("teacher/course_form.html", categories=categories, course=None)

        if level not in ("Beginner", "Intermediate", "Advanced"):
            level = "Beginner"

        cat = db.execute("SELECT id FROM categories WHERE id = ?", (category_id,)).fetchone()
        if not cat:
            flash("Please select a valid category.", "danger")
            return render_template("teacher/course_form.html", categories=categories, course=None)

        thumbnail_path = "img/thumbnails/python-foundations.svg"
        thumb_file = request.files.get("thumbnail")
        if thumb_file and thumb_file.filename:
            rel_path, _, err = save_uploaded_file(
                thumb_file, "thumbnails", current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
            )
            if err:
                flash(err, "danger")
                return render_template("teacher/course_form.html", categories=categories, course=None)
            thumbnail_path = rel_path

        slug = unique_course_slug(title)
        cur = db.execute(
            """
            INSERT INTO courses (
                teacher_id, category_id, title, slug, short_description, description,
                level, tags, thumbnail_path, duration_hours, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                g.current_user["id"],
                category_id,
                title,
                slug,
                short_description,
                description,
                level,
                tags,
                thumbnail_path,
                duration_hours,
            ),
        )
        new_course_id = cur.lastrowid

        admins = db.execute("SELECT id FROM users WHERE role = 'admin' AND is_active = 1").fetchall()
        for adm in admins:
            create_notification(
                adm["id"],
                "Course Pending Approval",
                f"{g.current_user['full_name']} submitted '{title}' for review.",
                category="info",
                link=url_for("admin.courses"),
            )
        log_activity(g.current_user["id"], "course_created", f"Created course '{title}' (pending approval)")
        db.commit()

        flash("Course created and submitted for administrator approval! Now add lessons and quizzes.", "success")
        return redirect(url_for("teacher.manage_course", course_id=new_course_id))

    return render_template("teacher/course_form.html", categories=categories, course=None)


@teacher_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@role_required("teacher")
def edit_course(course_id: int):
    """Edit course details and thumbnail."""
    course = _get_teacher_course_or_404(course_id)
    db = get_db()
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()

    if request.method == "POST":
        title = (request.form.get("title") or "").strip()
        short_description = (request.form.get("short_description") or "").strip()
        description = (request.form.get("description") or "").strip()
        category_id = safe_int(request.form.get("category_id"))
        level = (request.form.get("level") or "Beginner").strip()
        tags = (request.form.get("tags") or "").strip()
        try:
            duration_hours = max(0.5, float(request.form.get("duration_hours") or 4.0))
        except ValueError:
            duration_hours = 4.0

        if len(title) < 4 or len(short_description) < 10:
            flash("Please provide valid course title and summary.", "danger")
            return render_template("teacher/course_form.html", categories=categories, course=course)

        thumbnail_path = course["thumbnail_path"]
        thumb_file = request.files.get("thumbnail")
        if thumb_file and thumb_file.filename:
            rel_path, _, err = save_uploaded_file(
                thumb_file, "thumbnails", current_app.config["ALLOWED_IMAGE_EXTENSIONS"]
            )
            if err:
                flash(err, "danger")
                return render_template("teacher/course_form.html", categories=categories, course=course)
            thumbnail_path = rel_path

        db.execute(
            """
            UPDATE courses
            SET title = ?, slug = ?, short_description = ?, description = ?,
                category_id = ?, level = ?, tags = ?, thumbnail_path = ?,
                duration_hours = ?, updated_at = datetime('now')
            WHERE id = ?
            """,
            (
                title,
                unique_course_slug(title, exclude_course_id=course_id),
                short_description,
                description,
                category_id,
                level if level in ("Beginner", "Intermediate", "Advanced") else "Beginner",
                tags,
                thumbnail_path,
                duration_hours,
                course_id,
            ),
        )
        log_activity(g.current_user["id"], "course_updated", f"Updated course '{title}'")
        db.commit()
        flash("Course details updated.", "success")
        return redirect(url_for("teacher.manage_course", course_id=course_id))

    return render_template("teacher/course_form.html", categories=categories, course=course)


@teacher_bp.route("/courses/<int:course_id>/manage")
@role_required("teacher")
def manage_course(course_id: int):
    """Manage lessons, study materials, and quizzes for a course."""
    course = _get_teacher_course_or_404(course_id)
    db = get_db()
    lessons = db.execute(
        "SELECT * FROM lessons WHERE course_id = ? ORDER BY order_index, id", (course_id,)
    ).fetchall()
    materials = db.execute(
        "SELECT * FROM materials WHERE course_id = ? ORDER BY created_at DESC", (course_id,)
    ).fetchall()
    quizzes = db.execute(
        """
        SELECT q.*, (SELECT COUNT(*) FROM questions qs WHERE qs.quiz_id = q.id) AS question_count
        FROM quizzes q WHERE q.course_id = ? ORDER BY q.created_at DESC
        """,
        (course_id,),
    ).fetchall()
    return render_template(
        "teacher/manage_course.html",
        course=course,
        lessons=lessons,
        materials=materials,
        quizzes=quizzes,
    )


@teacher_bp.route("/courses/<int:course_id>/lessons/add", methods=["POST"])
@role_required("teacher")
def add_lesson(course_id: int):
    """Add a new video/text lesson to a teacher's course."""
    _get_teacher_course_or_404(course_id)
    db = get_db()

    title = (request.form.get("title") or "").strip()
    description = (request.form.get("description") or "").strip()
    content = (request.form.get("content") or "").strip()
    video_url = (request.form.get("video_url") or "").strip()
    video_type = "url" if video_url else "local"
    duration_minutes = max(1, safe_int(request.form.get("duration_minutes"), 15))
    order_index = max(1, safe_int(request.form.get("order_index"), 1))
    is_preview = 1 if request.form.get("is_preview") == "1" else 0

    if len(title) < 3:
        flash("Lesson title must be at least 3 characters.", "danger")
        return redirect(url_for("teacher.manage_course", course_id=course_id))

    video_file = request.files.get("video_file")
    if video_file and video_file.filename:
        rel_path, _, err = save_uploaded_file(
            video_file, "videos", current_app.config["ALLOWED_VIDEO_EXTENSIONS"]
        )
        if err:
            flash(err, "danger")
            return redirect(url_for("teacher.manage_course", course_id=course_id))
        video_url = rel_path
        video_type = "local"

    db.execute(
        """
        INSERT INTO lessons (course_id, title, description, content, video_url, video_type, duration_minutes, order_index, is_preview)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (course_id, title, description, content, video_url, video_type, duration_minutes, order_index, is_preview),
    )
    log_activity(g.current_user["id"], "lesson_added", f"Added lesson '{title}' to course #{course_id}")
    db.commit()
    flash("Lesson added successfully.", "success")
    return redirect(url_for("teacher.manage_course", course_id=course_id))


@teacher_bp.route("/lessons/<int:lesson_id>/delete", methods=["POST"])
@role_required("teacher")
def delete_lesson(lesson_id: int):
    """Delete a lesson owned by the teacher."""
    db = get_db()
    lesson = db.execute(
        "SELECT l.*, c.teacher_id FROM lessons l JOIN courses c ON c.id = l.course_id WHERE l.id = ?",
        (lesson_id,),
    ).fetchone()
    if not lesson:
        abort(404)
    if lesson["teacher_id"] != g.current_user["id"]:
        abort(403)
    db.execute("DELETE FROM lessons WHERE id = ?", (lesson_id,))
    db.commit()
    flash("Lesson removed.", "info")
    return redirect(url_for("teacher.manage_course", course_id=lesson["course_id"]))


@teacher_bp.route("/courses/<int:course_id>/materials/upload", methods=["POST"])
@role_required("teacher")
def upload_material(course_id: int):
    """Upload PDF or study material to a course."""
    _get_teacher_course_or_404(course_id)
    db = get_db()

    title = (request.form.get("title") or "").strip()
    description = (request.form.get("description") or "").strip()
    lesson_id = safe_int(request.form.get("lesson_id")) or None
    mat_file = request.files.get("material_file")

    if len(title) < 3:
        flash("Material title must be at least 3 characters.", "danger")
        return redirect(url_for("teacher.manage_course", course_id=course_id))

    rel_path, size_kb, err = save_uploaded_file(
        mat_file, "materials", current_app.config["ALLOWED_MATERIAL_EXTENSIONS"]
    )
    if err:
        flash(err, "danger")
        return redirect(url_for("teacher.manage_course", course_id=course_id))

    file_type = rel_path.rsplit(".", 1)[1].lower()
    db.execute(
        """
        INSERT INTO materials (course_id, lesson_id, title, description, file_path, file_type, file_size_kb, uploaded_by)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (course_id, lesson_id, title, description, rel_path, file_type, size_kb, g.current_user["id"]),
    )
    log_activity(g.current_user["id"], "material_uploaded", f"Uploaded '{title}' to course #{course_id}")
    db.commit()
    flash("Study material uploaded successfully.", "success")
    return redirect(url_for("teacher.manage_course", course_id=course_id))


@teacher_bp.route("/materials/<int:material_id>/delete", methods=["POST"])
@role_required("teacher")
def delete_material(material_id: int):
    """Delete a study material."""
    db = get_db()
    mat = db.execute(
        "SELECT m.*, c.teacher_id FROM materials m JOIN courses c ON c.id = m.course_id WHERE m.id = ?",
        (material_id,),
    ).fetchone()
    if not mat:
        abort(404)
    if mat["teacher_id"] != g.current_user["id"]:
        abort(403)
    db.execute("DELETE FROM materials WHERE id = ?", (material_id,))
    db.commit()
    flash("Study material deleted.", "info")
    return redirect(url_for("teacher.manage_course", course_id=mat["course_id"]))


@teacher_bp.route("/courses/<int:course_id>/quizzes/create", methods=["POST"])
@role_required("teacher")
def create_quiz(course_id: int):
    """Create a quiz or examination for a course."""
    _get_teacher_course_or_404(course_id)
    db = get_db()

    title = (request.form.get("title") or "").strip()
    description = (request.form.get("description") or "").strip()
    quiz_type = (request.form.get("quiz_type") or "quiz").strip()
    if quiz_type not in ("quiz", "exam"):
        quiz_type = "quiz"
    time_limit = max(1, safe_int(request.form.get("time_limit_minutes"), 15))
    max_attempts = max(1, safe_int(request.form.get("max_attempts"), 3))
    try:
        passing_pct = max(10.0, min(100.0, float(request.form.get("passing_percentage") or 60.0)))
    except ValueError:
        passing_pct = 60.0

    if len(title) < 3:
        flash("Quiz title must be at least 3 characters.", "danger")
        return redirect(url_for("teacher.manage_course", course_id=course_id))

    cur = db.execute(
        """
        INSERT INTO quizzes (course_id, title, description, quiz_type, time_limit_minutes, passing_percentage, max_attempts, is_published)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
        """,
        (course_id, title, description, quiz_type, time_limit, passing_pct, max_attempts),
    )
    quiz_id = cur.lastrowid
    db.commit()
    flash("Quiz created! Add MCQ questions below.", "success")
    return redirect(url_for("teacher.quiz_builder", quiz_id=quiz_id))


@teacher_bp.route("/quizzes/<int:quiz_id>/questions", methods=["GET", "POST"])
@role_required("teacher")
def quiz_builder(quiz_id: int):
    """Add and manage 4-option MCQ questions for a quiz."""
    db = get_db()
    quiz = db.execute(
        "SELECT q.*, c.teacher_id, c.title AS course_title FROM quizzes q JOIN courses c ON c.id = q.course_id WHERE q.id = ?",
        (quiz_id,),
    ).fetchone()
    if not quiz:
        abort(404)
    if quiz["teacher_id"] != g.current_user["id"]:
        abort(403)

    if request.method == "POST":
        q_text = (request.form.get("question_text") or "").strip()
        oa = (request.form.get("option_a") or "").strip()
        ob = (request.form.get("option_b") or "").strip()
        oc = (request.form.get("option_c") or "").strip()
        od = (request.form.get("option_d") or "").strip()
        correct = (request.form.get("correct_option") or "A").strip().upper()
        marks = max(1, safe_int(request.form.get("marks"), 5))
        explanation = (request.form.get("explanation") or "").strip()

        if not all([q_text, oa, ob, oc, od]) or correct not in ("A", "B", "C", "D"):
            flash("All four options and a valid correct option (A-D) are required.", "danger")
            return redirect(url_for("teacher.quiz_builder", quiz_id=quiz_id))

        next_idx = db.execute(
            "SELECT COALESCE(MAX(order_index), 0) + 1 AS nxt FROM questions WHERE quiz_id = ?",
            (quiz_id,),
        ).fetchone()["nxt"]

        db.execute(
            """
            INSERT INTO questions (quiz_id, question_text, option_a, option_b, option_c, option_d, correct_option, marks, explanation, order_index)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (quiz_id, q_text, oa, ob, oc, od, correct, marks, explanation, next_idx),
        )
        db.commit()
        flash("Question added to quiz.", "success")
        return redirect(url_for("teacher.quiz_builder", quiz_id=quiz_id))

    questions = db.execute(
        "SELECT * FROM questions WHERE quiz_id = ? ORDER BY order_index, id", (quiz_id,)
    ).fetchall()
    return render_template("teacher/quiz_builder.html", quiz=quiz, questions=questions)


@teacher_bp.route("/questions/<int:question_id>/delete", methods=["POST"])
@role_required("teacher")
def delete_question(question_id: int):
    """Remove a question from a teacher's quiz."""
    db = get_db()
    q = db.execute(
        """
        SELECT qs.*, q.id AS qid, c.teacher_id
        FROM questions qs
        JOIN quizzes q ON q.id = qs.quiz_id
        JOIN courses c ON c.id = q.course_id
        WHERE qs.id = ?
        """,
        (question_id,),
    ).fetchone()
    if not q:
        abort(404)
    if q["teacher_id"] != g.current_user["id"]:
        abort(403)
    db.execute("DELETE FROM questions WHERE id = ?", (question_id,))
    db.commit()
    flash("Question deleted.", "info")
    return redirect(url_for("teacher.quiz_builder", quiz_id=q["qid"]))


@teacher_bp.route("/students")
@role_required("teacher")
def students():
    """View enrolled students, their course progress, and quiz performance across teacher's courses."""
    db = get_db()
    tid = g.current_user["id"]

    enrollments = db.execute(
        """
        SELECT u.id AS student_id, u.full_name, u.email, u.avatar_color,
               c.id AS course_id, c.title AS course_title,
               e.progress_percent, e.status, e.enrolled_at,
               (SELECT COALESCE(AVG(qa.percentage), 0)
                FROM quiz_attempts qa
                JOIN quizzes q ON q.id = qa.quiz_id
                WHERE qa.student_id = u.id AND q.course_id = c.id AND qa.status = 'submitted') AS avg_quiz_pct
        FROM enrollments e
        JOIN courses c ON c.id = e.course_id
        JOIN users u ON u.id = e.student_id
        WHERE c.teacher_id = ?
        ORDER BY e.enrolled_at DESC
        """,
        (tid,),
    ).fetchall()

    recent_attempts = db.execute(
        """
        SELECT qa.*, u.full_name AS student_name, q.title AS quiz_title, c.title AS course_title
        FROM quiz_attempts qa
        JOIN users u ON u.id = qa.student_id
        JOIN quizzes q ON q.id = qa.quiz_id
        JOIN courses c ON c.id = q.course_id
        WHERE c.teacher_id = ? AND qa.status = 'submitted'
        ORDER BY qa.submitted_at DESC
        LIMIT 25
        """,
        (tid,),
    ).fetchall()

    return render_template(
        "teacher/students.html",
        enrollments=enrollments,
        recent_attempts=recent_attempts,
    )
