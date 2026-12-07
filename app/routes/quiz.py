from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from app.database import get_db
from app.security import role_required
from app.services.quiz_service import evaluate_and_submit_attempt, start_or_resume_attempt
from app.utils import safe_int

quiz_bp = Blueprint("quiz", __name__, url_prefix="/quiz")


@quiz_bp.route("/take/<int:quiz_id>", methods=["GET", "POST"])
@role_required("student")
def take_quiz(quiz_id: int):
    """Display timed quiz interface with 4-option MCQs and question navigation."""
    db = get_db()
    sid = g.current_user["id"]

    quiz = db.execute(
        "SELECT q.*, c.title AS course_title FROM quizzes q JOIN courses c ON c.id = q.course_id WHERE q.id = ?",
        (quiz_id,),
    ).fetchone()
    if not quiz or not quiz["is_published"]:
        abort(404)

    enrolled = db.execute(
        "SELECT id FROM enrollments WHERE student_id = ? AND course_id = ?",
        (sid, quiz["course_id"]),
    ).fetchone()
    if not enrolled:
        flash("You must be enrolled in this course to take its assessments.", "warning")
        return redirect(url_for("main.course_detail", course_id=quiz["course_id"]))

    attempt, err = start_or_resume_attempt(quiz_id, sid)
    if err or not attempt:
        flash(err or "Unable to start quiz.", "warning")
        return redirect(url_for("student.learn", course_id=quiz["course_id"]))

    questions = db.execute(
        "SELECT id, question_text, option_a, option_b, option_c, option_d, marks, order_index "
        "FROM questions WHERE quiz_id = ? ORDER BY order_index, id",
        (quiz_id,),
    ).fetchall()

    return render_template(
        "quiz/take.html",
        quiz=quiz,
        attempt=attempt,
        questions=questions,
    )


@quiz_bp.route("/submit/<int:attempt_id>", methods=["POST"])
@role_required("student")
def submit_quiz(attempt_id: int):
    """Evaluate and finalize a quiz attempt, preventing duplicate submissions."""
    db = get_db()
    sid = g.current_user["id"]

    attempt = db.execute("SELECT * FROM quiz_attempts WHERE id = ?", (attempt_id,)).fetchone()
    if not attempt:
        abort(404)
    if attempt["student_id"] != sid:
        abort(403)
    if attempt["status"] == "submitted":
        flash("This attempt was already submitted.", "info")
        return redirect(url_for("quiz.result", attempt_id=attempt_id))

    questions = db.execute(
        "SELECT id FROM questions WHERE quiz_id = ?", (attempt["quiz_id"],)
    ).fetchall()
    submitted_answers = {}
    for q in questions:
        val = request.form.get(f"question_{q['id']}")
        if val:
            submitted_answers[q["id"]] = val

    time_taken = safe_int(request.form.get("time_taken_seconds"), 60)
    updated, err = evaluate_and_submit_attempt(attempt_id, sid, submitted_answers, time_taken)
    if err or not updated:
        flash(err or "Submission error.", "danger")
        return redirect(url_for("quiz.history"))

    flash(
        f"Assessment submitted! Score: {updated['score']:.0f}/{updated['total_marks']:.0f} ({updated['percentage']:.1f}%).",
        "success" if updated["passed"] else "warning",
    )
    return redirect(url_for("quiz.result", attempt_id=attempt_id))


@quiz_bp.route("/result/<int:attempt_id>")
@role_required("student", "teacher", "admin")
def result(attempt_id: int):
    """Display evaluated quiz result with correct/incorrect breakdown."""
    db = get_db()
    attempt = db.execute(
        """
        SELECT qa.*, q.title AS quiz_title, q.passing_percentage, q.quiz_type,
               c.id AS course_id, c.title AS course_title, c.teacher_id,
               u.full_name AS student_name
        FROM quiz_attempts qa
        JOIN quizzes q ON q.id = qa.quiz_id
        JOIN courses c ON c.id = q.course_id
        JOIN users u ON u.id = qa.student_id
        WHERE qa.id = ?
        """,
        (attempt_id,),
    ).fetchone()
    if not attempt:
        abort(404)

    user = g.current_user
    if user["role"] == "student" and attempt["student_id"] != user["id"]:
        abort(403)
    if user["role"] == "teacher" and attempt["teacher_id"] != user["id"]:
        abort(403)

    if attempt["status"] != "submitted":
        return redirect(url_for("quiz.take_quiz", quiz_id=attempt["quiz_id"]))

    answers = db.execute(
        """
        SELECT qs.*, qans.selected_option, qans.is_correct, qans.marks_awarded
        FROM questions qs
        LEFT JOIN quiz_answers qans ON qans.question_id = qs.id AND qans.attempt_id = ?
        WHERE qs.quiz_id = ?
        ORDER BY qs.order_index, qs.id
        """,
        (attempt_id, attempt["quiz_id"]),
    ).fetchall()

    return render_template("quiz/result.html", attempt=attempt, answers=answers)


@quiz_bp.route("/history")
@role_required("student")
def history():
    """Display student's complete quiz & examination history with performance chart."""
    db = get_db()
    attempts = db.execute(
        """
        SELECT qa.*, q.title AS quiz_title, q.quiz_type, q.passing_percentage,
               c.id AS course_id, c.title AS course_title
        FROM quiz_attempts qa
        JOIN quizzes q ON q.id = qa.quiz_id
        JOIN courses c ON c.id = q.course_id
        WHERE qa.student_id = ? AND qa.status = 'submitted'
        ORDER BY qa.submitted_at DESC
        """,
        (g.current_user["id"],),
    ).fetchall()

    chart_data = {
        "labels": [a["quiz_title"][:22] for a in reversed(attempts)],
        "percentages": [a["percentage"] for a in reversed(attempts)],
    }
    return render_template("quiz/history.html", attempts=attempts, chart_data=chart_data)
