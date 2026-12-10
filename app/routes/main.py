from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for
from app.database import get_db
from app.security import role_required
from app.utils import log_activity, paginate_items, safe_int

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    """Render EduSmart landing page with real database statistics, popular courses, categories, and reviews."""
    db = get_db()

    stats = {
        "students": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'student' AND is_active = 1").fetchone()["cnt"],
        "teachers": db.execute("SELECT COUNT(*) AS cnt FROM users WHERE role = 'teacher' AND is_active = 1").fetchone()["cnt"],
        "courses": db.execute("SELECT COUNT(*) AS cnt FROM courses WHERE status = 'approved'").fetchone()["cnt"],
        "enrollments": db.execute("SELECT COUNT(*) AS cnt FROM enrollments").fetchone()["cnt"],
    }

    categories = db.execute(
        """
        SELECT cat.*, COUNT(c.id) AS course_count
        FROM categories cat
        LEFT JOIN courses c ON c.category_id = cat.id AND c.status = 'approved'
        GROUP BY cat.id
        ORDER BY course_count DESC, cat.name ASC
        """
    ).fetchall()

    popular_courses = db.execute(
        """
        SELECT c.*, cat.name AS category_name, u.full_name AS teacher_name,
               COUNT(DISTINCT e.id) AS enrollment_count,
               COALESCE(AVG(CASE WHEN r.is_visible = 1 THEN r.rating END), 0) AS avg_rating,
               COUNT(DISTINCT CASE WHEN r.is_visible = 1 THEN r.id END) AS review_count,
               (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS lesson_count
        FROM courses c
        JOIN categories cat ON cat.id = c.category_id
        JOIN users u ON u.id = c.teacher_id
        LEFT JOIN enrollments e ON e.course_id = c.id
        LEFT JOIN reviews r ON r.course_id = c.id
        WHERE c.status = 'approved'
        GROUP BY c.id
        ORDER BY c.is_featured DESC, enrollment_count DESC, avg_rating DESC
        LIMIT 6
        """
    ).fetchall()

    testimonials = db.execute(
        """
        SELECT r.rating, r.comment, r.created_at, u.full_name AS student_name,
               u.avatar_color, c.title AS course_title
        FROM reviews r
        JOIN users u ON u.id = r.student_id
        JOIN courses c ON c.id = r.course_id
        WHERE r.is_visible = 1 AND r.rating >= 4
        ORDER BY r.created_at DESC
        LIMIT 3
        """
    ).fetchall()

    return render_template(
        "main/index.html",
        stats=stats,
        categories=categories,
        popular_courses=popular_courses,
        testimonials=testimonials,
    )


@main_bp.route("/courses")
def courses():
    """Public searchable and filterable course catalog."""
    db = get_db()
    q = (request.args.get("q") or "").strip()
    category_slug = (request.args.get("category") or "").strip()
    level = (request.args.get("level") or "").strip()
    sort = (request.args.get("sort") or "popular").strip()

    sql = """
        SELECT c.*, cat.name AS category_name, cat.slug AS category_slug,
               u.full_name AS teacher_name,
               COUNT(DISTINCT e.id) AS enrollment_count,
               COALESCE(AVG(CASE WHEN r.is_visible = 1 THEN r.rating END), 0) AS avg_rating,
               COUNT(DISTINCT CASE WHEN r.is_visible = 1 THEN r.id END) AS review_count,
               (SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id) AS lesson_count
        FROM courses c
        JOIN categories cat ON cat.id = c.category_id
        JOIN users u ON u.id = c.teacher_id
        LEFT JOIN enrollments e ON e.course_id = c.id
        LEFT JOIN reviews r ON r.course_id = c.id
        WHERE c.status = 'approved'
    """
    params = []

    if q:
        sql += " AND (LOWER(c.title) LIKE ? OR LOWER(c.short_description) LIKE ? OR LOWER(c.tags) LIKE ?)"
        like = f"%{q.lower()}%"
        params.extend([like, like, like])
    if category_slug:
        sql += " AND cat.slug = ?"
        params.append(category_slug)
    if level in ("Beginner", "Intermediate", "Advanced"):
        sql += " AND c.level = ?"
        params.append(level)

    sql += " GROUP BY c.id"

    if sort == "newest":
        sql += " ORDER BY c.created_at DESC"
    elif sort == "rating":
        sql += " ORDER BY avg_rating DESC, enrollment_count DESC"
    else:
        sql += " ORDER BY enrollment_count DESC, c.is_featured DESC"

    courses_list = db.execute(sql, params).fetchall()
    page = max(1, safe_int(request.args.get("page"), 1))
    pagination = paginate_items(courses_list, page=page, per_page=6)
    categories = db.execute("SELECT * FROM categories ORDER BY name").fetchall()

    enrolled_ids = set()
    if g.current_user and g.current_user["role"] == "student":
        rows = db.execute(
            "SELECT course_id FROM enrollments WHERE student_id = ?",
            (g.current_user["id"],),
        ).fetchall()
        enrolled_ids = {r["course_id"] for r in rows}

    return render_template(
        "main/courses.html",
        courses=pagination["items"],
        pagination=pagination,
        categories=categories,
        enrolled_ids=enrolled_ids,
        filters={"q": q, "category": category_slug, "level": level, "sort": sort},
    )


@main_bp.route("/courses/<int:course_id>")
def course_detail(course_id: int):
    """Display full course overview, curriculum, materials preview, reviews, and discussions."""
    db = get_db()
    course = db.execute(
        """
        SELECT c.*, cat.name AS category_name, cat.slug AS category_slug,
               u.full_name AS teacher_name, u.bio AS teacher_bio, u.avatar_color AS teacher_color,
               COUNT(DISTINCT e.id) AS enrollment_count,
               COALESCE(AVG(CASE WHEN r.is_visible = 1 THEN r.rating END), 0) AS avg_rating,
               COUNT(DISTINCT CASE WHEN r.is_visible = 1 THEN r.id END) AS review_count
        FROM courses c
        JOIN categories cat ON cat.id = c.category_id
        JOIN users u ON u.id = c.teacher_id
        LEFT JOIN enrollments e ON e.course_id = c.id
        LEFT JOIN reviews r ON r.course_id = c.id
        WHERE c.id = ?
        GROUP BY c.id
        """,
        (course_id,),
    ).fetchone()

    if not course:
        return render_template("errors/404.html"), 404

    is_owner_or_admin = (
        g.current_user
        and (g.current_user["role"] == "admin" or g.current_user["id"] == course["teacher_id"])
    )
    if course["status"] != "approved" and not is_owner_or_admin:
        return render_template("errors/404.html"), 404

    lessons = db.execute(
        "SELECT * FROM lessons WHERE course_id = ? ORDER BY order_index, id",
        (course_id,),
    ).fetchall()
    materials = db.execute(
        "SELECT * FROM materials WHERE course_id = ? ORDER BY created_at DESC",
        (course_id,),
    ).fetchall()
    quizzes = db.execute(
        """
        SELECT q.*, (SELECT COUNT(*) FROM questions qs WHERE qs.quiz_id = q.id) AS question_count
        FROM quizzes q
        WHERE q.course_id = ? AND q.is_published = 1
        ORDER BY q.created_at
        """,
        (course_id,),
    ).fetchall()

    reviews = db.execute(
        """
        SELECT r.*, u.full_name AS student_name, u.avatar_color
        FROM reviews r
        JOIN users u ON u.id = r.student_id
        WHERE r.course_id = ? AND r.is_visible = 1
        ORDER BY r.created_at DESC
        """,
        (course_id,),
    ).fetchall()

    threads = db.execute(
        """
        SELECT d.*, u.full_name AS author_name, u.role AS author_role, u.avatar_color
        FROM discussions d
        JOIN users u ON u.id = d.user_id
        WHERE d.course_id = ? AND d.parent_id IS NULL AND d.is_visible = 1
        ORDER BY d.created_at DESC
        """,
        (course_id,),
    ).fetchall()

    replies_raw = db.execute(
        """
        SELECT d.*, u.full_name AS author_name, u.role AS author_role, u.avatar_color
        FROM discussions d
        JOIN users u ON u.id = d.user_id
        WHERE d.course_id = ? AND d.parent_id IS NOT NULL AND d.is_visible = 1
        ORDER BY d.created_at ASC
        """,
        (course_id,),
    ).fetchall()
    replies_by_parent = {}
    for rep in replies_raw:
        replies_by_parent.setdefault(rep["parent_id"], []).append(rep)

    enrollment = None
    if g.current_user and g.current_user["role"] == "student":
        enrollment = db.execute(
            "SELECT * FROM enrollments WHERE student_id = ? AND course_id = ?",
            (g.current_user["id"], course_id),
        ).fetchone()

    return render_template(
        "main/course_detail.html",
        course=course,
        lessons=lessons,
        materials=materials,
        quizzes=quizzes,
        reviews=reviews,
        threads=threads,
        replies_by_parent=replies_by_parent,
        enrollment=enrollment,
    )


@main_bp.route("/courses/<int:course_id>/review", methods=["POST"])
@role_required("student")
def submit_review(course_id: int):
    """Allow an enrolled student to submit or update a course review."""
    db = get_db()
    enrolled = db.execute(
        "SELECT id FROM enrollments WHERE student_id = ? AND course_id = ?",
        (g.current_user["id"], course_id),
    ).fetchone()
    if not enrolled:
        flash("You must be enrolled in this course to submit a review.", "warning")
        return redirect(url_for("main.course_detail", course_id=course_id))

    try:
        rating = int(request.form.get("rating", 5))
    except ValueError:
        rating = 5
    rating = max(1, min(5, rating))
    comment = (request.form.get("comment") or "").strip()
    if len(comment) < 5:
        flash("Please write at least 5 characters for your review.", "danger")
        return redirect(url_for("main.course_detail", course_id=course_id))

    db.execute(
        """
        INSERT INTO reviews (course_id, student_id, rating, comment)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(course_id, student_id) DO UPDATE SET
            rating = excluded.rating,
            comment = excluded.comment,
            created_at = datetime('now')
        """,
        (course_id, g.current_user["id"], rating, comment),
    )
    log_activity(g.current_user["id"], "review_submitted", f"Reviewed course #{course_id} ({rating}/5)")
    db.commit()
    flash("Thank you! Your course review has been saved.", "success")
    return redirect(url_for("main.course_detail", course_id=course_id))

@main_bp.route("/health")
def health_check():
    """Return service and SQLite connectivity health status."""
    db = get_db()
    db.execute("SELECT 1").fetchone()
    return jsonify({"status": "ok", "database": "connected", "app": "EduSmart"}), 200

@main_bp.route("/api/courses/search")
def api_courses_search():
    """Return matching approved courses as JSON."""
    db = get_db()
    q = (request.args.get("q") or "").strip().lower()
    sql = (
        "SELECT c.id, c.title, c.slug, c.level, c.duration_hours, cat.name AS category_name "
        "FROM courses c JOIN categories cat ON cat.id = c.category_id "
        "WHERE c.status = 'approved'"
    )
    params = []
    if q:
        sql += " AND (LOWER(c.title) LIKE ? OR LOWER(c.tags) LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like])
    sql += " ORDER BY c.is_featured DESC, c.id ASC LIMIT 12"
    rows = [dict(r) for r in db.execute(sql, params).fetchall()]
    return jsonify({"count": len(rows), "courses": rows})
