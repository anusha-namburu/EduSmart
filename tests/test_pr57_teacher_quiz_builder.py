from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_teacher_quiz_and_question_lifecycle(app, client):
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    with app.app_context():
        cid = get_db().execute("SELECT id FROM courses WHERE slug = 'python-foundations'").fetchone()["id"]
    token = get_csrf_token(client, f"/teacher/courses/{cid}/manage")

    client.post(
        f"/teacher/courses/{cid}/quizzes/create",
        data={"csrf_token": token, "title": "Module Checkup", "quiz_type": "quiz", "time_limit_minutes": "10", "passing_percentage": "60"},
        follow_redirects=True,
    )
    with app.app_context():
        qid = get_db().execute("SELECT id FROM quizzes WHERE title = 'Module Checkup'").fetchone()["id"]

    q_resp = client.post(
        f"/teacher/quizzes/{qid}/questions",
        data={
            "csrf_token": token,
            "question_text": "Which literal creates a tuple?",
            "option_a": "[1, 2]",
            "option_b": "(1, 2)",
            "option_c": "{1, 2}",
            "option_d": "<1, 2>",
            "correct_option": "B",
            "marks": "5",
        },
        follow_redirects=True,
    )
    assert "Which literal creates a tuple?" in q_resp.get_data(as_text=True)

    with app.app_context():
        question_id = get_db().execute("SELECT id FROM questions WHERE quiz_id = ? LIMIT 1", (qid,)).fetchone()["id"]
    del_q = client.post(f"/teacher/questions/{question_id}/delete", data={"csrf_token": token}, follow_redirects=True)
    assert "Question deleted" in del_q.get_data(as_text=True)
