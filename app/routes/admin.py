import os
from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, send_file, url_for
from app.database import get_db
from app.security import role_required
from app.services.certificate_pdf import generate_admin_platform_report_pdf
from app.utils import create_notification, log_activity, slugify

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    """Admin executive dashboard with real-time database metrics, charts, and activity log."""
    db = get_db()

    stats = {
        "students": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'student'").fetchone()["cnt"],
        "teachers": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'teacher'").fetchone()["cnt"],
        "courses": db.execute("SELECT COUNT(*) AS cnt FROM courses").fetchone()["cnt"],
        "pending_courses": db.execute("SELECT COUNT(*) AS cnt FROM courses WHERE status = 'pending'").fetchone()["cnt"],
        "enrollments": db.execute("SELECT COUNT(*) AS cnt FROM enrollments").fetchone()["cnt"],
        "certificates": db.execute("SELECT COUNT(*) AS cnt FROM certificates").fetchone()["cnt"],
    }

    category_breakdown = db.execute(
        """
        SELECT cat.name, COUNT(DISTINCT c.id) AS courses_cnt, COUNT(DISTINCT e.id) AS enroll_cnt
        FROM categories cat
        LEFT JOIN courses c ON c.category_id = cat.id AND c.status = 'approved'
        LEFT JOIN enrollments e ON e.course_id = c.id
        GROUP BY cat.id
        ORDER BY enroll_cnt DESC, cat.name ASC
        """
    ).fetchall()

    pending_courses = db.execute(
        """
        SELECT c.*, u.full_name AS teacher_name, cat.name AS category_name
        FROM courses c
        JOIN users u ON u.id = c.teacher_id
        JOIN categories cat ON cat.id = c.category_id
        WHERE c.status = 'pending'
        ORDER BY c.created_at DESC
        """
    ).fetchall()

    recent_activities = db.execute(
        """
        SELECT a.*, u.full_name, u.role
        FROM activity_logs a
        LEFT JOIN users u ON u.id = a.user_id
        ORDER BY a.created_at DESC
        LIMIT 12
        """
    ).fetchall()

    cat_chart = {
        "labels": [r["name"] for r in category_breakdown],
        "enrollments": [r["enroll_cnt"] for r in category_breakdown],
        "courses": [r["courses_cnt"] for r in category_breakdown],
    }

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        pending_courses=pending_courses,
        recent_activities=recent_activities,
        cat_chart=cat_chart,
    )


@admin_bp.route("/users")
@role_required("admin")
def users():
    """Manage student and teacher accounts."""
    db = get_db()
    role_filter = (request.args.get("role") or "").strip()
    sql = "SELECT id, full_name, email, role, is_active, created_at FROM users"
    params = []
    if role_filter in ("student", "teacher", "admin"):
        sql += " WHERE role = ?"
        params.append(role_filter)
    sql += " ORDER BY created_at DESC"
    users_list = db.execute(sql, params).fetchall()
    return render_template("admin/users.html", users=users_list, role_filter=role_filter)


@admin_bp.route("/users/<int:user_id>/toggle-active", methods=["POST"])
@role_required("admin")
def toggle_user_active(user_id: int):
    """Activate or deactivate a student or teacher account."""
    if user_id == g.current_user["id"]:
        flash("You cannot deactivate your own administrator account.", "warning")
        return redirect(url_for("admin.users"))

    db = get_db()
    user = db.execute("SELECT id, full_name, is_active, role FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        abort(404)

    new_state = 0 if user["is_active"] else 1
    db.execute("UPDATE users SET is_active = ? WHERE id = ?", (new_state, user_id))
    action_label = "activated" if new_state else "deactivated"
    log_activity(g.current_user["id"], f"user_{action_label}", f"{action_label.title()} {user['role']} {user['full_name']}")
    db.commit()
    flash(f"User '{user['full_name']}' has been {action_label}.", "success")
    return redirect(url_for("admin.users"))


@admin_bp.route("/courses")
@role_required("admin")
def courses():
    """View and approve or reject platform courses."""
    db = get_db()
    status_filter = (request.args.get("status") or "").strip()
    sql = """
        SELECT c.*, u.full_name AS teacher_name, cat.name AS category_name,
               (SELECT COUNT(*) FROM enrollments e WHERE e.course_id = c.id) AS enrollment_count,
               (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS lesson_count
        FROM courses c
        JOIN users u ON u.id = c.teacher_id
        JOIN categories cat ON cat.id = c.category_id
    """
    params = []
    if status_filter in ("pending", "approved", "rejected"):
        sql += " WHERE c.status = ?"
        params.append(status_filter)
    sql += " ORDER BY CASE c.status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1 ELSE 2 END, c.created_at DESC"
    courses_list = db.execute(sql, params).fetchall()
    return render_template("admin/courses.html", courses=courses_list, status_filter=status_filter)


@admin_bp.route("/courses/<int:course_id>/approve", methods=["POST"])
@role_required("admin")
def approve_course(course_id: int):
    """Approve a submitted course and notify its teacher."""
    db = get_db()
    course = db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if not course:
        abort(404)
    db.execute(
        "UPDATE courses SET status = 'approved', rejection_reason = '', updated_at = datetime('now') WHERE id = ?",
        (course_id,),
    )
    create_notification(
        course["teacher_id"],
        "Course Approved!",
        f"Your course '{course['title']}' has been approved and is now live in the catalog.",
        category="success",
        link=url_for("main.course_detail", course_id=course_id),
    )
    log_activity(g.current_user["id"], "course_approved", f"Approved course '{course['title']}'")
    db.commit()
    flash(f"Course '{course['title']}' approved.", "success")
    return redirect(url_for("admin.courses"))


@admin_bp.route("/courses/<int:course_id>/reject", methods=["POST"])
@role_required("admin")
def reject_course(course_id: int):
    """Reject a submitted course with feedback."""
    db = get_db()
    course = db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if not course:
        abort(404)
    reason = (request.form.get("reason") or "Needs curriculum updates before publication.").strip()
    db.execute(
        "UPDATE courses SET status = 'rejected', rejection_reason = ?, updated_at = datetime('now') WHERE id = ?",
        (reason, course_id),
    )
    create_notification(
        course["teacher_id"],
        "Course Requires Revision",
        f"Your course '{course['title']}' was not approved: {reason}",
        category="warning",
        link=url_for("teacher.manage_course", course_id=course_id),
    )
    log_activity(g.current_user["id"], "course_rejected", f"Rejected course '{course['title']}': {reason}")
    db.commit()
    flash(f"Course '{course['title']}' marked as rejected.", "info")
    return redirect(url_for("admin.courses"))


@admin_bp.route("/categories", methods=["GET", "POST"])
@role_required("admin")
def categories():
    """Create and manage course categories."""
    db = get_db()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        description = (request.form.get("description") or "").strip()
        icon = (request.form.get("icon") or "bi-book").strip()
        if len(name) < 2:
            flash("Category name must be at least 2 characters.", "danger")
            return redirect(url_for("admin.categories"))

        slug = slugify(name)
        existing = db.execute(
            "SELECT id FROM categories WHERE LOWER(name) = LOWER(?) OR slug = ?",
            (name, slug),
        ).fetchone()
        if existing:
            flash("A category with that name already exists.", "warning")
            return redirect(url_for("admin.categories"))

        db.execute(
            "INSERT INTO categories (name, slug, description, icon) VALUES (?, ?, ?, ?)",
            (name, slug, description, icon),
        )
        log_activity(g.current_user["id"], "category_created", f"Created category '{name}'")
        db.commit()
        flash(f"Category '{name}' created.", "success")
        return redirect(url_for("admin.categories"))

    cats = db.execute(
        """
        SELECT cat.*, COUNT(c.id) AS course_count
        FROM categories cat
        LEFT JOIN courses c ON c.category_id = cat.id
        GROUP BY cat.id
        ORDER BY cat.name
        """
    ).fetchall()
    return render_template("admin/categories.html", categories=cats)


@admin_bp.route("/enrollments")
@role_required("admin")
def enrollments():
    """View all student enrollments across the platform."""
    db = get_db()
    rows = db.execute(
        """
        SELECT e.*, u.full_name AS student_name, u.email AS student_email,
               c.title AS course_title, t.full_name AS teacher_name
        FROM enrollments e
        JOIN users u ON u.id = e.student_id
        JOIN courses c ON c.id = e.course_id
        JOIN users t ON t.id = c.teacher_id
        ORDER BY e.enrolled_at DESC
        """
    ).fetchall()
    return render_template("admin/enrollments.html", enrollments=rows)


@admin_bp.route("/moderation")
@role_required("admin")
def moderation():
    """Moderate flagged or visible discussions and course reviews."""
    db = get_db()
    discussions = db.execute(
        """
        SELECT d.*, u.full_name AS author_name, u.role AS author_role, c.title AS course_title
        FROM discussions d
        JOIN users u ON u.id = d.user_id
        JOIN courses c ON c.id = d.course_id
        ORDER BY d.is_flagged DESC, d.created_at DESC
        """
    ).fetchall()
    reviews = db.execute(
        """
        SELECT r.*, u.full_name AS student_name, c.title AS course_title
        FROM reviews r
        JOIN users u ON u.id = r.student_id
        JOIN courses c ON c.id = r.course_id
        ORDER BY r.is_flagged DESC, r.created_at DESC
        """
    ).fetchall()
    return render_template("admin/moderation.html", discussions=discussions, reviews=reviews)


@admin_bp.route("/moderation/discussion/<int:discussion_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_discussion_visibility(discussion_id: int):
    """Hide or restore a discussion post."""
    db = get_db()
    post = db.execute("SELECT * FROM discussions WHERE id = ?", (discussion_id,)).fetchone()
    if not post:
        abort(404)
    new_vis = 0 if post["is_visible"] else 1
    db.execute("UPDATE discussions SET is_visible = ?, is_flagged = 0 WHERE id = ?", (new_vis, discussion_id))
    log_activity(g.current_user["id"], "moderation_discussion", f"Set discussion #{discussion_id} visible={new_vis}")
    db.commit()
    flash("Discussion moderation status updated.", "success")
    return redirect(url_for("admin.moderation"))


@admin_bp.route("/moderation/review/<int:review_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_review_visibility(review_id: int):
    """Hide or restore a course review."""
    db = get_db()
    rev = db.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
    if not rev:
        abort(404)
    new_vis = 0 if rev["is_visible"] else 1
    db.execute("UPDATE reviews SET is_visible = ?, is_flagged = 0 WHERE id = ?", (new_vis, review_id))
    log_activity(g.current_user["id"], "moderation_review", f"Set review #{review_id} visible={new_vis}")
    db.commit()
    flash("Review moderation status updated.", "success")
    return redirect(url_for("admin.moderation"))


def _build_analytics_metrics():
    db = get_db()
    metrics = {
        "total_students": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'student'").fetchone()["cnt"],
        "total_teachers": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'teacher'").fetchone()["cnt"],
        "approved_courses": db.execute("SELECT COUNT(*) AS cnt FROM courses WHERE status = 'approved'").fetchone()["cnt"],
        "pending_courses": db.execute("SELECT COUNT(*) AS cnt FROM courses WHERE status = 'pending'").fetchone()["cnt"],
        "total_enrollments": db.execute("SELECT COUNT(*) AS cnt FROM enrollments").fetchone()["cnt"],
        "completed_enrollments": db.execute("SELECT COUNT(*) AS cnt FROM enrollments WHERE status = 'completed'").fetchone()["cnt"],
        "total_quiz_attempts": db.execute("SELECT COUNT(*) AS cnt FROM quiz_attempts WHERE status = 'submitted'").fetchone()["cnt"],
        "avg_quiz_percentage": float(
            db.execute("SELECT COALESCE(AVG(percentage), 0) AS avg_p FROM quiz_attempts WHERE status = 'submitted'").fetchone()["avg_p"]
            or 0.0
        ),
        "total_certificates": db.execute("SELECT COUNT(*) AS cnt FROM certificates").fetchone()["cnt"],
        "top_courses": db.execute(
            """
            SELECT c.title, cat.name AS category_name, COUNT(e.id) AS enrollments,
                   COALESCE(AVG(e.progress_percent), 0) AS avg_progress
            FROM courses c
            JOIN categories cat ON cat.id = c.category_id
            LEFT JOIN enrollments e ON e.course_id = c.id
            WHERE c.status = 'approved'
            GROUP BY c.id
            ORDER BY enrollments DESC, avg_progress DESC
            LIMIT 10
            """
        ).fetchall(),
        "quiz_pass_fail": db.execute(
            """
            SELECT SUM(CASE WHEN passed = 1 THEN 1 ELSE 0 END) AS passed_cnt,
                   SUM(CASE WHEN passed = 0 THEN 1 ELSE 0 END) AS failed_cnt
            FROM quiz_attempts WHERE status = 'submitted'
            """
        ).fetchone(),
    }
    return metrics


@admin_bp.route("/analytics")
@role_required("admin")
def analytics():
    """Platform-wide analytics and downloadable PDF reporting."""
    metrics = _build_analytics_metrics()
    return render_template("admin/analytics.html", metrics=metrics)


@admin_bp.route("/reports/download")
@role_required("admin")
def download_report():
    """Generate and download a PDF executive analytics report."""
    metrics = _build_analytics_metrics()
    out_path = os.path.join(current_app.config["UPLOAD_FOLDER"], "certificates", "edusmart_platform_report.pdf")
    generate_admin_platform_report_pdf(out_path, metrics)
    return send_file(out_path, as_attachment=True, download_name="EduSmart_Platform_Report.pdf")
