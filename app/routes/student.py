import os
from flask import Blueprint, abort, current_app, flash, g, jsonify, redirect, render_template, request, send_file, url_for

from app.database import get_db
from app.security import role_required
from app.services.certificate_pdf import ensure_certificate_for_student
from app.services.recommender import recommend_courses_for_student
from app.utils import create_notification, log_activity, recalculate_enrollment_progress, resolve_stored_file_path

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/dashboard")
@role_required("student")
def dashboard():
    """Personalized student dashboard with real progress, quiz charts, and AI recommendations."""
    db = get_db()
    sid = g.current_user["id"]

    enrollments = db.execute(
        """
        SELECT e.*, c.title, c.level, c.thumbnail_path, c.duration_hours,
               cat.name AS category_name, u.full_name AS teacher_name,
               (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS total_lessons,
               (SELECT COUNT(*) FROM progress p WHERE p.student_id = e.student_id AND p.course_id = c.id AND p.is_completed = 1) AS completed_lessons
        FROM enrollments e
        JOIN courses c ON c.id = e.course_id
        JOIN categories cat ON cat.id = c.category_id
        JOIN users u ON u.id = c.teacher_id
        WHERE e.student_id = ?
        ORDER BY e.last_accessed_at DESC
        """,
        (sid,),
    ).fetchall()

    quiz_attempts = db.execute(
        """
        SELECT qa.*, q.title AS quiz_title, c.title AS course_title
        FROM quiz_attempts qa
        JOIN quizzes q ON q.id = qa.quiz_id
        JOIN courses c ON c.id = q.course_id
        WHERE qa.student_id = ? AND qa.status = 'submitted'
        ORDER BY qa.submitted_at DESC
        LIMIT 8
        """,
        (sid,),
    ).fetchall()

    cert_count = db.execute(
        "SELECT COUNT(*) AS cnt FROM certificates WHERE student_id = ?", (sid,)
    ).fetchone()["cnt"]
    completed_courses = sum(1 for e in enrollments if e["status"] == "completed")
    avg_quiz = (
        round(sum(a["percentage"] for a in quiz_attempts) / len(quiz_attempts), 1)
        if quiz_attempts
        else 0.0
    )

    recommendations = recommend_courses_for_student(sid, limit=4)

    recent_notifications = db.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 5",
        (sid,),
    ).fetchall()

    # Chart payloads from real DB records
    quiz_chart = {
        "labels": [a["quiz_title"][:22] for a in reversed(quiz_attempts)],
        "scores": [a["percentage"] for a in reversed(quiz_attempts)],
    }
    progress_chart = {
        "labels": [e["title"][:22] for e in enrollments[:6]],
        "values": [e["progress_percent"] for e in enrollments[:6]],
    }

    return render_template(
        "student/dashboard.html",
        enrollments=enrollments,
        quiz_attempts=quiz_attempts,
        recommendations=recommendations,
        recent_notifications=recent_notifications,
        stats={
            "enrolled": len(enrollments),
            "completed": completed_courses,
            "avg_quiz": avg_quiz,
            "certificates": cert_count,
        },
        quiz_chart=quiz_chart,
        progress_chart=progress_chart,
    )


@student_bp.route("/courses")
@role_required("student")
def my_courses():
    """List all courses the student is enrolled in."""
    db = get_db()
    sid = g.current_user["id"]
    enrollments = db.execute(
        """
        SELECT e.*, c.title, c.short_description, c.level, c.thumbnail_path, c.duration_hours,
               cat.name AS category_name, u.full_name AS teacher_name,
               (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS total_lessons,
               (SELECT COUNT(*) FROM progress p WHERE p.student_id = e.student_id AND p.course_id = c.id AND p.is_completed = 1) AS completed_lessons
        FROM enrollments e
        JOIN courses c ON c.id = e.course_id
        JOIN categories cat ON cat.id = c.category_id
        JOIN users u ON u.id = c.teacher_id
        WHERE e.student_id = ?
        ORDER BY e.last_accessed_at DESC
        """,
        (sid,),
    ).fetchall()
    return render_template("student/my_courses.html", enrollments=enrollments)


@student_bp.route("/enroll/<int:course_id>", methods=["POST"])
@role_required("student")
def enroll(course_id: int):
    """Enroll the student in an approved course."""
    db = get_db()
    course = db.execute(
        "SELECT id, title, teacher_id, status FROM courses WHERE id = ? AND status = 'approved'",
        (course_id,),
    ).fetchone()
    if not course:
        abort(404)

    existing = db.execute(
        "SELECT id FROM enrollments WHERE student_id = ? AND course_id = ?",
        (g.current_user["id"], course_id),
    ).fetchone()
    if existing:
        flash("You are already enrolled in this course.", "info")
        return redirect(url_for("student.learn", course_id=course_id))

    db.execute(
        "INSERT INTO enrollments (student_id, course_id, status, progress_percent) VALUES (?, ?, 'active', 0.0)",
        (g.current_user["id"], course_id),
    )
    create_notification(
        g.current_user["id"],
        "Enrollment Confirmed",
        f"You are now enrolled in '{course['title']}'. Start learning Module 1!",
        category="success",
        link=url_for("student.learn", course_id=course_id),
    )
    create_notification(
        course["teacher_id"],
        "New Course Enrollment",
        f"{g.current_user['full_name']} enrolled in your course '{course['title']}'.",
        category="info",
        link=url_for("teacher.students"),
    )
    log_activity(g.current_user["id"], "course_enrolled", f"Enrolled in '{course['title']}'")
    db.commit()

    flash(f"Successfully enrolled in '{course['title']}'!", "success")
    return redirect(url_for("student.learn", course_id=course_id))


@student_bp.route("/learn/<int:course_id>")
@student_bp.route("/learn/<int:course_id>/lesson/<int:lesson_id>")
@role_required("student")
def learn(course_id: int, lesson_id: int | None = None):
    """Course learning workspace with video/text lesson player, materials, quizzes, and progress toggle."""
    db = get_db()
    sid = g.current_user["id"]

    enrollment = db.execute(
        "SELECT * FROM enrollments WHERE student_id = ? AND course_id = ?",
        (sid, course_id),
    ).fetchone()
    if not enrollment:
        flash("Please enroll in this course to access lessons.", "warning")
        return redirect(url_for("main.course_detail", course_id=course_id))

    course = db.execute(
        """
        SELECT c.*, cat.name AS category_name, u.full_name AS teacher_name
        FROM courses c
        JOIN categories cat ON cat.id = c.category_id
        JOIN users u ON u.id = c.teacher_id
        WHERE c.id = ?
        """,
        (course_id,),
    ).fetchone()
    if not course:
        abort(404)

    lessons = db.execute(
        "SELECT * FROM lessons WHERE course_id = ? ORDER BY order_index, id",
        (course_id,),
    ).fetchall()

    active_lesson = None
    if lessons:
        if lesson_id:
            for l in lessons:
                if l["id"] == lesson_id:
                    active_lesson = l
                    break
        if active_lesson is None:
            active_lesson = lessons[0]

    progress_rows = db.execute(
        "SELECT lesson_id, is_completed FROM progress WHERE student_id = ? AND course_id = ?",
        (sid, course_id),
    ).fetchall()
    completed_lesson_ids = {r["lesson_id"] for r in progress_rows if r["is_completed"]}

    materials = db.execute(
        "SELECT * FROM materials WHERE course_id = ? ORDER BY created_at DESC",
        (course_id,),
    ).fetchall()

    quizzes = db.execute(
        """
        SELECT q.*,
               (SELECT COUNT(*) FROM questions qs WHERE qs.quiz_id = q.id) AS question_count,
               (SELECT COUNT(*) FROM quiz_attempts qa WHERE qa.quiz_id = q.id AND qa.student_id = ? AND qa.status = 'submitted') AS attempts_used,
               (SELECT MAX(percentage) FROM quiz_attempts qa WHERE qa.quiz_id = q.id AND qa.student_id = ? AND qa.status = 'submitted') AS best_score
        FROM quizzes q
        WHERE q.course_id = ? AND q.is_published = 1
        ORDER BY q.created_at
        """,
        (sid, sid, course_id),
    ).fetchall()

    db.execute(
        "UPDATE enrollments SET last_accessed_at = datetime('now') WHERE id = ?",
        (enrollment["id"],),
    )
    db.commit()

    return render_template(
        "student/learn.html",
        course=course,
        enrollment=enrollment,
        lessons=lessons,
        active_lesson=active_lesson,
        completed_lesson_ids=completed_lesson_ids,
        materials=materials,
        quizzes=quizzes,
    )


@student_bp.route("/progress/toggle/<int:lesson_id>", methods=["POST"])
@role_required("student")
def toggle_progress(lesson_id: int):
    """Toggle completion status of a lesson for an enrolled student."""
    db = get_db()
    sid = g.current_user["id"]

    lesson = db.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    if not lesson:
        abort(404)

    enrolled = db.execute(
        "SELECT id FROM enrollments WHERE student_id = ? AND course_id = ?",
        (sid, lesson["course_id"]),
    ).fetchone()
    if not enrolled:
        abort(403)

    existing = db.execute(
        "SELECT * FROM progress WHERE student_id = ? AND lesson_id = ?",
        (sid, lesson_id),
    ).fetchone()

    if existing and existing["is_completed"]:
        new_state = 0
        db.execute(
            "UPDATE progress SET is_completed = 0, completed_at = NULL, updated_at = datetime('now') WHERE id = ?",
            (existing["id"],),
        )
    else:
        new_state = 1
        db.execute(
            """
            INSERT INTO progress (student_id, course_id, lesson_id, is_completed, completed_at)
            VALUES (?, ?, ?, 1, datetime('now'))
            ON CONFLICT(student_id, lesson_id) DO UPDATE SET
                is_completed = 1,
                completed_at = datetime('now'),
                updated_at = datetime('now')
            """,
            (sid, lesson["course_id"], lesson_id),
        )

    new_pct = recalculate_enrollment_progress(sid, lesson["course_id"])
    if new_pct >= 100.0:
        ensure_certificate_for_student(sid, lesson["course_id"])
    db.commit()

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"completed": bool(new_state), "progress_percent": new_pct})

    flash("Lesson progress updated.", "success")
    return redirect(url_for("student.learn", course_id=lesson["course_id"], lesson_id=lesson_id))


@student_bp.route("/materials/<int:material_id>/download")
@role_required("student", "teacher", "admin")
def download_material(material_id: int):
    """Securely serve a study material file if the user has course access."""
    db = get_db()
    material = db.execute(
        "SELECT m.*, c.teacher_id FROM materials m JOIN courses c ON c.id = m.course_id WHERE m.id = ?",
        (material_id,),
    ).fetchone()
    if not material:
        abort(404)

    user = g.current_user
    if user["role"] == "student":
        enrolled = db.execute(
            "SELECT id FROM enrollments WHERE student_id = ? AND course_id = ?",
            (user["id"], material["course_id"]),
        ).fetchone()
        if not enrolled:
            abort(403)
    elif user["role"] == "teacher" and material["teacher_id"] != user["id"]:
        abort(403)

    abs_path = resolve_stored_file_path(material["file_path"])
    if not os.path.exists(abs_path):
        abort(404)

    download_name = f"{material['title'].replace(' ', '_')}.{material['file_type']}"
    return send_file(abs_path, as_attachment=True, download_name=download_name)


@student_bp.route("/certificates")
@role_required("student")
def certificates():
    """List unlocked and available certificates for completed courses."""
    db = get_db()
    sid = g.current_user["id"]

    completed_enrollments = db.execute(
        "SELECT course_id FROM enrollments WHERE student_id = ? AND (status = 'completed' OR progress_percent >= 100.0)",
        (sid,),
    ).fetchall()
    for row in completed_enrollments:
        ensure_certificate_for_student(sid, row["course_id"])

    certs = db.execute(
        """
        SELECT cert.*, c.title AS course_title, c.level, c.duration_hours,
               cat.name AS category_name, u.full_name AS teacher_name
        FROM certificates cert
        JOIN courses c ON c.id = cert.course_id
        JOIN categories cat ON cat.id = c.category_id
        JOIN users u ON u.id = c.teacher_id
        WHERE cert.student_id = ?
        ORDER BY cert.issued_at DESC
        """,
        (sid,),
    ).fetchall()
    return render_template("student/certificates.html", certificates=certs)


@student_bp.route("/certificates/<int:course_id>/download")
@role_required("student")
def download_certificate(course_id: int):
    """Generate (if needed) and download the ReportLab PDF certificate for a completed course."""
    cert, err = ensure_certificate_for_student(g.current_user["id"], course_id)
    if err or not cert:
        flash(err or "Unable to generate certificate.", "warning")
        return redirect(url_for("student.certificates"))

    abs_path = resolve_stored_file_path(cert["pdf_path"])
    if not os.path.exists(abs_path):
        abort(404)

    return send_file(
        abs_path,
        as_attachment=True,
        download_name=f"EduSmart_Certificate_{cert['certificate_code']}.pdf",
    )
