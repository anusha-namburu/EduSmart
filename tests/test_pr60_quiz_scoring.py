from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_quiz_partial_scoring_persists_answers(app, client):
    login_as(client, "aarav@edusmart.edu", "Student@123")
    with app.app_context():
        db = get_db()
        cid = db.execute("SELECT id FROM courses WHERE slug = 'applied-data-science-python'").fetchone()["id"]
        qid = db.execute("SELECT id FROM quizzes WHERE course_id = ?", (cid,)).fetchone()["id"]
        qs = db.execute("SELECT id, correct_option FROM questions WHERE quiz_id = ? ORDER BY order_index", (qid,)).fetchall()

    client.get(f"/quiz/take/{qid}")
    with app.app_context():
        att_id = get_db().execute(
            "SELECT id FROM quiz_attempts WHERE quiz_id = ? AND status = 'in_progress' ORDER BY id DESC LIMIT 1",
            (qid,),
        ).fetchone()["id"]

    token = get_csrf_token(client, f"/quiz/take/{qid}")
    data = {"csrf_token": token, "time_taken_seconds": "45"}
    # Only answer the first question correctly
    data[f"question_{qs[0]['id']}"] = qs[0]["correct_option"]
    resp = client.post(f"/quiz/submit/{att_id}", data=data, follow_redirects=True)
    assert resp.status_code == 200
    assert "25.0%" in resp.get_data(as_text=True)
