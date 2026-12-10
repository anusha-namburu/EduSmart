from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_teacher_add_and_delete_lesson(app, client):
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    with app.app_context():
        cid = get_db().execute("SELECT id FROM courses WHERE slug = 'python-foundations'").fetchone()["id"]
    token = get_csrf_token(client, f"/teacher/courses/{cid}/manage")

    add_resp = client.post(
        f"/teacher/courses/{cid}/lessons/add",
        data={"csrf_token": token, "title": "Unit Testing Lab", "duration_minutes": "25", "order_index": "8", "content": "Pytest basics."},
        follow_redirects=True,
    )
    assert "Unit Testing Lab" in add_resp.get_data(as_text=True)

    with app.app_context():
        lid = get_db().execute("SELECT id FROM lessons WHERE title = 'Unit Testing Lab'").fetchone()["id"]
    client.post(f"/teacher/lessons/{lid}/delete", data={"csrf_token": token}, follow_redirects=True)
    with app.app_context():
        assert get_db().execute("SELECT id FROM lessons WHERE id = ?", (lid,)).fetchone() is None
