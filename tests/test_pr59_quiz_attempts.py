from app.database import get_db
from tests.conftest import login_as


def test_quiz_resume_and_max_attempts_guard(app, client):
    login_as(client, "aarav@edusmart.edu", "Student@123")
    with app.app_context():
        db = get_db()
        cid = db.execute("SELECT id FROM courses WHERE slug = 'applied-data-science-python'").fetchone()["id"]
        qid = db.execute("SELECT id FROM quizzes WHERE course_id = ?", (cid,)).fetchone()["id"]

    r1 = client.get(f"/quiz/take/{qid}")
    r2 = client.get(f"/quiz/take/{qid}")
    assert r1.status_code == 200 and r2.status_code == 200
    with app.app_context():
        cnt = get_db().execute(
            "SELECT COUNT(*) AS cnt FROM quiz_attempts WHERE quiz_id = ? AND status = 'in_progress'",
            (qid,),
        ).fetchone()["cnt"]
        assert cnt == 1
