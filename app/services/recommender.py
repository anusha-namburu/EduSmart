import re
from collections import Counter
from app.database import get_db

LEVEL_ORDER = {"Beginner": 1, "Intermediate": 2, "Advanced": 3}


def _tokenize(text: str) -> set[str]:
    """Extract normalized alphanumeric tokens from text."""
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(t) >= 2}


def recommend_courses_for_student(student_id: int, limit: int = 4) -> list[dict]:
    """
    Transparent Python-based personalized course recommendation engine.

    Considers:
    1. Student declared interests (keyword overlap)
    2. Preferred learning categories
    3. Previously enrolled & completed courses (category/tag affinity + level progression)
    4. Quiz performance (average score guides Beginner vs Intermediate/Advanced readiness)
    5. Learning history (recently accessed/completed lesson topics)
    6. Course ratings and popularity
    """
    db = get_db()
    student = db.execute(
        "SELECT id, full_name, interests, preferred_categories, learning_goal FROM users WHERE id = ?",
        (student_id,),
    ).fetchone()
    if not student:
        return []

    # 1. Gather student enrollment & completion history
    enrollments = db.execute(
        """
        SELECT e.course_id, e.status, e.progress_percent,
               c.category_id, c.level, c.tags, c.title, cat.name AS category_name
        FROM enrollments e
        JOIN courses c ON c.id = e.course_id
        JOIN categories cat ON cat.id = c.category_id
        WHERE e.student_id = ?
        """,
        (student_id,),
    ).fetchall()

    enrolled_ids = {row["course_id"] for row in enrollments}
    completed_courses = [row for row in enrollments if row["status"] == "completed"]
    enrolled_category_counts = Counter(row["category_id"] for row in enrollments)
    history_tokens = set()
    completed_max_level_by_cat = {}

    for row in enrollments:
        history_tokens |= _tokenize(f"{row['title']} {row['tags']} {row['category_name']}")
        if row["status"] == "completed":
            lvl = LEVEL_ORDER.get(row["level"], 1)
            prev = completed_max_level_by_cat.get(row["category_id"], 0)
            if lvl > prev:
                completed_max_level_by_cat[row["category_id"]] = lvl

    # 2. Recent lesson learning history
    recent_progress = db.execute(
        """
        SELECT c.category_id, c.tags, l.title AS lesson_title
        FROM progress p
        JOIN lessons l ON l.id = p.lesson_id
        JOIN courses c ON c.id = p.course_id
        WHERE p.student_id = ?
        ORDER BY p.updated_at DESC
        LIMIT 15
        """,
        (student_id,),
    ).fetchall()
    recent_cat_counts = Counter(row["category_id"] for row in recent_progress)
    for row in recent_progress:
        history_tokens |= _tokenize(f"{row['lesson_title']} {row['tags']}")

    # 3. Quiz performance across submitted attempts
    quiz_stats = db.execute(
        """
        SELECT qa.percentage, c.category_id
        FROM quiz_attempts qa
        JOIN quizzes q ON q.id = qa.quiz_id
        JOIN courses c ON c.id = q.course_id
        WHERE qa.student_id = ? AND qa.status = 'submitted'
        """,
        (student_id,),
    ).fetchall()

    if quiz_stats:
        avg_quiz_pct = sum(r["percentage"] for r in quiz_stats) / len(quiz_stats)
    else:
        avg_quiz_pct = None

    # 4. Student explicit preferences
    interest_tokens = _tokenize(f"{student['interests']} {student['learning_goal']}")
    preferred_cat_raw = {
        item.strip().lower()
        for item in (student["preferred_categories"] or "").split(",")
        if item.strip()
    }

    # 5. Candidate courses (approved, not already enrolled)
    candidates = db.execute(
        """
        SELECT c.*, cat.name AS category_name, cat.slug AS category_slug,
               u.full_name AS teacher_name,
               COALESCE((SELECT AVG(r.rating) FROM reviews r WHERE r.course_id = c.id AND r.is_visible = 1), 0) AS avg_rating,
               COALESCE((SELECT COUNT(*) FROM reviews r WHERE r.course_id = c.id AND r.is_visible = 1), 0) AS review_count,
               COALESCE((SELECT COUNT(*) FROM enrollments e WHERE e.course_id = c.id), 0) AS enrollment_count,
               COALESCE((SELECT COUNT(*) FROM lessons l WHERE l.course_id = c.id), 0) AS lesson_count
        FROM courses c
        JOIN categories cat ON cat.id = c.category_id
        JOIN users u ON u.id = c.teacher_id
        WHERE c.status = 'approved'
        """
    ).fetchall()

    scored_recommendations = []

    for course in candidates:
        if course["id"] in enrolled_ids:
            continue

        score = 0.0
        reasons = []

        course_tokens = _tokenize(
            f"{course['title']} {course['short_description']} {course['tags']} {course['category_name']}"
        )
        cat_id_str = str(course["category_id"])
        cat_name_lower = course["category_name"].lower()
        cat_slug_lower = course["category_slug"].lower()

        # Signal A: Preferred learning categories (max 25 pts)
        if cat_id_str in preferred_cat_raw or cat_name_lower in preferred_cat_raw or cat_slug_lower in preferred_cat_raw:
            score += 25.0
            reasons.append(f"Matches your preferred category: {course['category_name']}")

        # Signal B: Student interests & goal keyword match (max 25 pts)
        interest_overlap = sorted(interest_tokens & course_tokens)
        if interest_overlap:
            pts = min(25.0, 7.0 + len(interest_overlap) * 6.0)
            score += pts
            sample_kw = ", ".join(interest_overlap[:3])
            reasons.append(f"Aligns with your interests ({sample_kw})")

        # Signal C: Enrollment & learning history affinity + level progression (max 25 pts)
        cat_affinity = enrolled_category_counts.get(course["category_id"], 0) + recent_cat_counts.get(course["category_id"], 0)
        history_overlap = sorted(history_tokens & course_tokens)
        course_lvl = LEVEL_ORDER.get(course["level"], 1)
        completed_lvl = completed_max_level_by_cat.get(course["category_id"], 0)

        if completed_lvl and course_lvl == completed_lvl + 1:
            score += 22.0
            reasons.append(
                f"Next-step {course['level']} course building on your completed {course['category_name']} coursework"
            )
        elif cat_affinity > 0:
            score += min(16.0, 9.0 + cat_affinity * 2.5)
            reasons.append(f"Builds on your recent learning history in {course['category_name']}")
        elif history_overlap:
            score += min(12.0, 5.0 + len(history_overlap) * 2.5)
            reasons.append(f"Related to topics you studied ({', '.join(history_overlap[:2])})")

        # Signal D: Quiz performance readiness (max 15 pts)
        if avg_quiz_pct is not None:
            if avg_quiz_pct >= 75.0 and course["level"] in ("Intermediate", "Advanced"):
                score += 15.0
                reasons.append(
                    f"Recommended for your strong {avg_quiz_pct:.0f}% quiz average ({course['level']} level)"
                )
            elif avg_quiz_pct < 65.0 and course["level"] == "Beginner":
                score += 15.0
                reasons.append(
                    f"Foundational {course['level']} course suited to strengthen your {avg_quiz_pct:.0f}% quiz score"
                )
            elif 65.0 <= avg_quiz_pct < 75.0 and course["level"] in ("Beginner", "Intermediate"):
                score += 10.0
                reasons.append(f"Paced for your {avg_quiz_pct:.0f}% assessment performance")
        else:
            if course["level"] == "Beginner":
                score += 8.0
                reasons.append("Beginner-friendly starting path")

        # Signal E: Course rating & community validation (max 10 pts)
        avg_rating = float(course["avg_rating"] or 0.0)
        review_count = int(course["review_count"] or 0)
        if avg_rating >= 4.0 and review_count > 0:
            score += min(10.0, avg_rating * 1.8)
            reasons.append(f"Highly rated ({avg_rating:.1f}/5 from {review_count} reviews)")
        elif course["enrollment_count"] > 0:
            score += min(6.0, course["enrollment_count"] * 1.2)

        # Ensure baseline discoverability when a new student has sparse profile
        if not reasons:
            reasons.append(f"Popular {course['level']} course in {course['category_name']}")
            score += 5.0

        normalized_score = min(99, max(35, round(score)))
        item = dict(course)
        item["recommendation_score"] = normalized_score
        item["recommendation_reasons"] = reasons[:3]
        scored_recommendations.append(item)

    scored_recommendations.sort(
        key=lambda c: (c["recommendation_score"], c["avg_rating"], c["enrollment_count"]),
        reverse=True,
    )
    return scored_recommendations[:limit]
