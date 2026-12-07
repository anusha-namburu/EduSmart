from datetime import datetime, timezone
from app.database import get_db
from app.utils import create_notification, log_activity


def start_or_resume_attempt(quiz_id: int, student_id: int) -> tuple[dict | None, str | None]:
    """
    Start a new quiz attempt or return an existing in-progress attempt.
    Prevents exceeding max_attempts or accessing unpublished quizzes.
    """
    db = get_db()
    quiz = db.execute(
        "SELECT * FROM quizzes WHERE id = ? AND is_published = 1", (quiz_id,)
    ).fetchone()
    if not quiz:
        return None, "Quiz not found or unavailable."

    questions = db.execute(
        "SELECT * FROM questions WHERE quiz_id = ? ORDER BY order_index, id", (quiz_id,)
    ).fetchall()
    if not questions:
        return None, "This quiz has no questions yet."

    in_progress = db.execute(
        "SELECT * FROM quiz_attempts WHERE quiz_id = ? AND student_id = ? AND status = 'in_progress' "
        "ORDER BY id DESC LIMIT 1",
        (quiz_id, student_id),
    ).fetchone()
    if in_progress:
        return dict(in_progress), None

    submitted_cnt = db.execute(
        "SELECT COUNT(*) AS cnt FROM quiz_attempts WHERE quiz_id = ? AND student_id = ? AND status = 'submitted'",
        (quiz_id, student_id),
    ).fetchone()["cnt"]
    if submitted_cnt >= quiz["max_attempts"]:
        return None, f"You have reached the maximum of {quiz['max_attempts']} attempts for this assessment."

    total_marks = sum(q["marks"] for q in questions)
    cur = db.execute(
        "INSERT INTO quiz_attempts (quiz_id, student_id, status, total_marks) VALUES (?, ?, 'in_progress', ?)",
        (quiz_id, student_id, total_marks),
    )
    db.commit()
    attempt = db.execute("SELECT * FROM quiz_attempts WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(attempt), None


def evaluate_and_submit_attempt(attempt_id: int, student_id: int, submitted_answers: dict[int, str], time_taken_seconds: int = 0) -> tuple[dict | None, str | None]:
    """
    Evaluate an in-progress quiz attempt, prevent duplicate submissions,
    persist per-question results, and notify the student.
    """
    db = get_db()
    attempt = db.execute(
        "SELECT * FROM quiz_attempts WHERE id = ? AND student_id = ?",
        (attempt_id, student_id),
    ).fetchone()
    if not attempt:
        return None, "Quiz attempt not found."
    if attempt["status"] == "submitted":
        return None, "This quiz attempt has already been submitted."

    quiz = db.execute(
        "SELECT q.*, c.title AS course_title FROM quizzes q JOIN courses c ON c.id = q.course_id WHERE q.id = ?",
        (attempt["quiz_id"],),
    ).fetchone()
    questions = db.execute(
        "SELECT * FROM questions WHERE quiz_id = ? ORDER BY order_index, id",
        (attempt["quiz_id"],),
    ).fetchall()

    total_marks = 0.0
    earned_marks = 0.0

    for q in questions:
        total_marks += float(q["marks"])
        selected = (submitted_answers.get(q["id"]) or "").strip().upper()
        if selected not in ("A", "B", "C", "D"):
            selected = None
        is_correct = 1 if selected == q["correct_option"] else 0
        awarded = float(q["marks"]) if is_correct else 0.0
        earned_marks += awarded

        db.execute(
            """
            INSERT INTO quiz_answers (attempt_id, question_id, selected_option, is_correct, marks_awarded)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(attempt_id, question_id) DO UPDATE SET
                selected_option = excluded.selected_option,
                is_correct = excluded.is_correct,
                marks_awarded = excluded.marks_awarded
            """,
            (attempt_id, q["id"], selected, is_correct, awarded),
        )

    percentage = round((earned_marks / total_marks) * 100.0, 1) if total_marks > 0 else 0.0
    passed = 1 if percentage >= float(quiz["passing_percentage"]) else 0

    max_seconds = int(quiz["time_limit_minutes"]) * 60
    bounded_time = max(1, min(int(time_taken_seconds or 1), max_seconds + 30))

    db.execute(
        """
        UPDATE quiz_attempts
        SET status = 'submitted',
            score = ?,
            total_marks = ?,
            percentage = ?,
            passed = ?,
            submitted_at = ?,
            time_taken_seconds = ?
        WHERE id = ? AND status = 'in_progress'
        """,
        (
            earned_marks,
            total_marks,
            percentage,
            passed,
            datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
            bounded_time,
            attempt_id,
        ),
    )

    status_label = "Passed" if passed else "Needs Review"
    create_notification(
        student_id,
        f"Quiz Evaluated: {quiz['title']}",
        f"You scored {earned_marks:.0f}/{total_marks:.0f} ({percentage:.1f}%) — {status_label}.",
        category="success" if passed else "warning",
        link=f"/quiz/result/{attempt_id}",
    )
    log_activity(
        student_id,
        "quiz_submitted",
        f"Submitted '{quiz['title']}' ({quiz['course_title']}): {percentage:.1f}%",
    )
    db.commit()

    updated = db.execute("SELECT * FROM quiz_attempts WHERE id = ?", (attempt_id,)).fetchone()
    return dict(updated), None
