from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_discussion_thread_reply_flag_and_resolve(app, client):
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    with app.app_context():
        t = get_db().execute(
            "SELECT d.id, d.course_id FROM discussions d JOIN courses c ON c.id = d.course_id "
            "JOIN users u ON u.id = c.teacher_id WHERE u.email = 'marcus.vance@edusmart.edu' AND d.parent_id IS NULL LIMIT 1"
        ).fetchone()
    token = get_csrf_token(client, f"/courses/{t['course_id']}")
    client.post(
        f"/discussions/post/{t['course_id']}",
        data={"csrf_token": token, "parent_id": str(t["id"]), "content": "Check Module 2 slides for details."},
        follow_redirects=True,
    )
    client.post(f"/discussions/{t['id']}/resolve", data={"csrf_token": token}, follow_redirects=True)
    with app.app_context():
        row = get_db().execute("SELECT is_resolved FROM discussions WHERE id = ?", (t["id"],)).fetchone()
        assert row["is_resolved"] == 1
