from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, url_for
from app.database import get_db
from app.security import login_required
from app.utils import get_unread_notification_count

notification_bp = Blueprint("notification", __name__, url_prefix="/notifications")


@notification_bp.route("/")
@login_required
def index():
    """Display the user's notification center."""
    db = get_db()
    items = db.execute(
        "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
        (g.current_user["id"],),
    ).fetchall()
    return render_template("notifications/index.html", notifications=items)


@notification_bp.route("/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_read(notif_id: int):
    """Mark a single notification as read."""
    db = get_db()
    notif = db.execute("SELECT * FROM notifications WHERE id = ?", (notif_id,)).fetchone()
    if not notif:
        abort(404)
    if notif["user_id"] != g.current_user["id"]:
        abort(403)
    db.execute("UPDATE notifications SET is_read = 1 WHERE id = ?", (notif_id,))
    db.commit()
    return redirect(url_for("notification.index"))


@notification_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    """Mark all notifications for the current user as read."""
    db = get_db()
    db.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (g.current_user["id"],))
    db.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("notification.index"))


@notification_bp.route("/api/unread-count")
@login_required
def unread_count():
    """Return unread notification count as JSON."""
    return jsonify({"unread_count": get_unread_notification_count(g.current_user["id"])})
