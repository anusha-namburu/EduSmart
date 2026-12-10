from app.database import get_db
from tests.conftest import login_as


def test_quiz_history_and_cross_student_result_403(app, client):
    login_as(client, "ethan@edusmart.edu", "Student@123")
    hist = client.get("/quiz/history")
    assert hist.status_code == 200

    with app.app_context():
        aarav_att = get_db().execute(
            "SELECT qa.id FROM quiz_attempts qa JOIN users u ON u.id = qa.student_id WHERE u.email = 'aarav@edusmart.edu' LIMIT 1"
        ).fetchone()
    assert client.get(f"/quiz/result/{aarav_att['id']}").status_code == 403
