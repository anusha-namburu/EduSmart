from flask import Blueprint, abort, flash, g, redirect, request, url_for
from app.database import get_db
from app.security import login_required
from app.utils import create_notification, log_activity, safe_int

discussion_bp = Blueprint("discussion", __name__, url_prefix="/discussions")


@discussion_bp.route("/post/<int:course_id>", methods=["POST"])
@login_required
def post_message(course_id: int):
    """Post a new discussion question or reply on a course page."""
    db = get_db()
    course = db.execute("SELECT * FROM courses WHERE id = ?", (course_id,)).fetchone()
    if not course:
        abort(404)

    user = g.current_user
    if user["role"] == "student":
        enrolled = db.execute(
            "SELECT id FROM enrollments WHERE student_id = ? AND course_id = ?",
            (user["id"], course_id),
        ).fetchone()
        if not enrolled:
            flash("Please enroll in this course to participate in discussions.", "warning")
            return redirect(url_for("main.course_detail", course_id=course_id))
    elif user["role"] == "teacher" and course["teacher_id"] != user["id"]:
        abort(403)

    parent_id = safe_int(request.form.get("parent_id")) or None
    title = (request.form.get("title") or "").strip()
    content = (request.form.get("content") or "").strip()

    if len(content) < 3:
        flash("Message content must be at least 3 characters.", "danger")
        return redirect(url_for("main.course_detail", course_id=course_id))

    if parent_id is None and len(title) < 3:
        flash("Please provide a clear topic title for your question.", "danger")
        return redirect(url_for("main.course_detail", course_id=course_id))

    db.execute(
        "INSERT INTO discussions (course_id, user_id, parent_id, title, content) VALUES (?, ?, ?, ?, ?)",
        (course_id, user["id"], parent_id, title, content),
    )

    if parent_id is None and user["id"] != course["teacher_id"]:
        create_notification(
            course["teacher_id"],
            f"New Question in {course['title']}",
            f"{user['full_name']} asked: {title}",
            category="info",
            link=url_for("main.course_detail", course_id=course_id),
        )
    elif parent_id is not None:
        parent = db.execute("SELECT user_id FROM discussions WHERE id = ?", (parent_id,)).fetchone()
        if parent and parent["user_id"] != user["id"]:
            create_notification(
                parent["user_id"],
                f"New Reply in {course['title']}",
                f"{user['full_name']} replied to your discussion thread.",
                category="info",
                link=url_for("main.course_detail", course_id=course_id),
            )

    log_activity(user["id"], "discussion_posted", f"Posted in course #{course_id}")
    db.commit()
    flash("Discussion posted.", "success")
    return redirect(url_for("main.course_detail", course_id=course_id) + "#discussions")


@discussion_bp.route("/<int:discussion_id>/resolve", methods=["POST"])
@login_required
def mark_resolved(discussion_id: int):
    """Allow the course teacher or admin to mark a discussion thread resolved."""
    db = get_db()
    post = db.execute(
        "SELECT d.*, c.teacher_id FROM discussions d JOIN courses c ON c.id = d.course_id WHERE d.id = ?",
        (discussion_id,),
    ).fetchone()
    if not post:
        abort(404)
    if g.current_user["role"] != "admin" and g.current_user["id"] != post["teacher_id"]:
        abort(403)
    db.execute("UPDATE discussions SET is_resolved = 1 WHERE id = ?", (discussion_id,))
    db.commit()
    flash("Discussion marked as resolved.", "success")
    return redirect(url_for("main.course_detail", course_id=post["course_id"]) + "#discussions")


@discussion_bp.route("/<int:discussion_id>/flag", methods=["POST"])
@login_required
def flag_discussion(discussion_id: int):
    """Flag a discussion post for administrator moderation."""
    db = get_db()
    post = db.execute("SELECT * FROM discussions WHERE id = ?", (discussion_id,)).fetchone()
    if not post:
        abort(404)
    db.execute("UPDATE discussions SET is_flagged = 1 WHERE id = ?", (discussion_id,))
    db.commit()
    flash("Post flagged for administrator review.", "info")
    return redirect(url_for("main.course_detail", course_id=post["course_id"]) + "#discussions")
