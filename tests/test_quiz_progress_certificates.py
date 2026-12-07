from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_quiz_submission_evaluation_and_duplicate_prevention(app, client):
    login_as(client, "aarav@edusmart.edu", "Student@123")

    with app.app_context():
        db = get_db()
        # Applied Data Science course (aarav is enrolled in it)
        course = db.execute("SELECT id FROM courses WHERE slug = 'applied-data-science-python'").fetchone()
        quiz = db.execute("SELECT id FROM quizzes WHERE course_id = ?", (course["id"],)).fetchone()
        questions = db.execute("SELECT id, correct_option FROM questions WHERE quiz_id = ?", (quiz["id"],)).fetchall()
        quiz_id = quiz["id"]

    # Start quiz attempt
    take_resp = client.get(f"/quiz/take/{quiz_id}")
    assert take_resp.status_code == 200

    with app.app_context():
        attempt = get_db().execute(
            "SELECT id FROM quiz_attempts WHERE quiz_id = ? AND status = 'in_progress' ORDER BY id DESC LIMIT 1",
            (quiz_id,),
        ).fetchone()
        assert attempt is not None
        attempt_id = attempt["id"]

    token = get_csrf_token(client, f"/quiz/take/{quiz_id}")
    form_data = {"csrf_token": token, "time_taken_seconds": "95"}
    # Answer all correctly
    for q in questions:
        form_data[f"question_{q['id']}"] = q["correct_option"]

    sub_resp = client.post(f"/quiz/submit/{attempt_id}", data=form_data, follow_redirects=True)
    assert sub_resp.status_code == 200
    assert "100.0%" in sub_resp.get_data(as_text=True)

    with app.app_context():
        done = get_db().execute("SELECT * FROM quiz_attempts WHERE id = ?", (attempt_id,)).fetchone()
        assert done["status"] == "submitted"
        assert done["percentage"] == 100.0
        assert done["passed"] == 1

    # Duplicate submission on same attempt_id must not re-evaluate
    dup_resp = client.post(f"/quiz/submit/{attempt_id}", data=form_data, follow_redirects=True)
    assert "already submitted" in dup_resp.get_data(as_text=True).lower()


def test_progress_tracking_and_certificate_generation(app, client):
    login_as(client, "lucas@edusmart.edu", "Student@123")

    with app.app_context():
        db = get_db()
        lucas = db.execute("SELECT id FROM users WHERE email = 'lucas@edusmart.edu'").fetchone()
        course = db.execute("SELECT id FROM courses WHERE slug = 'python-foundations'").fetchone()
        lessons = db.execute("SELECT id FROM lessons WHERE course_id = ? ORDER BY order_index", (course["id"],)).fetchall()
        course_id = course["id"]
        last_lesson_id = lessons[-1]["id"]
        lucas_id = lucas["id"]

    # Lucas already completed 2 of 3 lessons; completing the 3rd reaches 100% and unlocks PDF certificate
    token = get_csrf_token(client, f"/student/learn/{course_id}")
    prog_resp = client.post(
        f"/student/progress/toggle/{last_lesson_id}",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert prog_resp.status_code == 200

    with app.app_context():
        enr = get_db().execute(
            "SELECT status, progress_percent FROM enrollments WHERE student_id = ? AND course_id = ?",
            (lucas_id, course_id),
        ).fetchone()
        assert enr["progress_percent"] == 100.0
        assert enr["status"] == "completed"

    cert_resp = client.get(f"/student/certificates/{course_id}/download")
    assert cert_resp.status_code == 200
    assert cert_resp.headers["Content-Type"] == "application/pdf"
    assert cert_resp.data[:4] == b"%PDF"
