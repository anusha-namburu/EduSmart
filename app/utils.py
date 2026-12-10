import os
import re
from flask import current_app
from app.database import get_db


def resolve_stored_file_path(rel_path: str) -> str:
    """Resolve a stored relative path (uploads/... or img/...) to an absolute filesystem path."""
    if not rel_path:
        return ""
    norm = rel_path.replace("\\", "/").lstrip("/")
    if norm.startswith("uploads/"):
        sub = norm[len("uploads/"):]
        return os.path.join(current_app.config["UPLOAD_FOLDER"], *sub.split("/"))
    return os.path.join(current_app.root_path, "static", *norm.split("/"))


def slugify(text: str) -> str:
    """Convert text into a URL-friendly slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9\s-]", "", text or "").strip().lower()
    return re.sub(r"[\s_-]+", "-", cleaned) or "item"


def unique_course_slug(title: str, exclude_course_id: int | None = None) -> str:
    """Generate a unique slug for a course."""
    db = get_db()
    base = slugify(title)
    candidate = base
    counter = 1
    while True:
        if exclude_course_id is not None:
            existing = db.execute(
                "SELECT id FROM courses WHERE slug = ? AND id != ?",
                (candidate, exclude_course_id),
            ).fetchone()
        else:
            existing = db.execute(
                "SELECT id FROM courses WHERE slug = ?",
                (candidate,),
            ).fetchone()
        if not existing:
            return candidate
        counter += 1
        candidate = f"{base}-{counter}"


def create_notification(user_id: int, title: str, message: str, category: str = "info", link: str = "") -> None:
    """Create an in-app notification for a user."""
    if category not in ("info", "success", "warning", "danger"):
        category = "info"
    db = get_db()
    db.execute(
        "INSERT INTO notifications (user_id, title, message, category, link) VALUES (?, ?, ?, ?, ?)",
        (user_id, title, message, category, link),
    )


def log_activity(user_id: int | None, action: str, details: str = "") -> None:
    """Record a platform activity event for admin monitoring."""
    db = get_db()
    db.execute(
        "INSERT INTO activity_logs (user_id, action, details) VALUES (?, ?, ?)",
        (user_id, action, details),
    )


def get_unread_notification_count(user_id: int) -> int:
    """Return unread notification count for a user."""
    db = get_db()
    row = db.execute(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
        (user_id,),
    ).fetchone()
    return row["cnt"] if row else 0


def recalculate_enrollment_progress(student_id: int, course_id: int) -> float:
    """
    Recalculate a student's completion percentage for a course based on completed lessons,
    update enrollments table, and issue a completion notification + certificate record when 100%.
    """
    db = get_db()
    total_row = db.execute(
        "SELECT COUNT(*) AS cnt FROM lessons WHERE course_id = ?", (course_id,)
    ).fetchone()
    total_lessons = total_row["cnt"] if total_row else 0

    if total_lessons == 0:
        pct = 0.0
    else:
        done_row = db.execute(
            "SELECT COUNT(*) AS cnt FROM progress WHERE student_id = ? AND course_id = ? AND is_completed = 1",
            (student_id, course_id),
        ).fetchone()
        done_lessons = done_row["cnt"] if done_row else 0
        pct = round((done_lessons / total_lessons) * 100.0, 1)

    enrollment = db.execute(
        "SELECT id, status FROM enrollments WHERE student_id = ? AND course_id = ?",
        (student_id, course_id),
    ).fetchone()
    if not enrollment:
        return pct

    if total_lessons > 0 and pct >= 100.0:
        was_completed = enrollment["status"] == "completed"
        db.execute(
            "UPDATE enrollments SET progress_percent = 100.0, status = 'completed', "
            "completed_at = COALESCE(completed_at, datetime('now')), last_accessed_at = datetime('now') "
            "WHERE student_id = ? AND course_id = ?",
            (student_id, course_id),
        )
        if not was_completed:
            course = db.execute("SELECT title FROM courses WHERE id = ?", (course_id,)).fetchone()
            course_title = course["title"] if course else "your course"
            create_notification(
                student_id,
                "Course Completed!",
                f"Congratulations! You completed 100% of '{course_title}'. Your certificate is ready.",
                category="success",
                link="/student/certificates",
            )
            log_activity(student_id, "course_completed", f"Completed course #{course_id}: {course_title}")
    else:
        db.execute(
            "UPDATE enrollments SET progress_percent = ?, status = 'active', "
            "completed_at = NULL, last_accessed_at = datetime('now') "
            "WHERE student_id = ? AND course_id = ?",
            (pct, student_id, course_id),
        )
    return pct


def safe_int(value, default: int = 0) -> int:
    """Safely parse an integer."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default

def paginate_items(items: list, page: int = 1, per_page: int = 6) -> dict:
    """Slice a sequence into a single page and return pagination metadata."""
    total = len(items)
    per_page = max(1, int(per_page))
    total_pages = max(1, (total + per_page - 1) // per_page)
    current = max(1, min(int(page or 1), total_pages))
    start = (current - 1) * per_page
    end = start + per_page
    return {
        "items": items[start:end],
        "page": current,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "has_prev": current > 1,
        "has_next": current < total_pages,
    }
