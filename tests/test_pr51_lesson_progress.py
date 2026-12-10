from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_lesson_progress_toggle_and_ajax_response(app, client):
    login_as(client, "lucas@edusmart.edu", "Student@123")
    with app.app_context():
        db = get_db()
        cid = db.execute("SELECT id FROM courses WHERE slug = 'python-foundations'").fetchone()["id"]
        lid = db.execute("SELECT id FROM lessons WHERE course_id = ? ORDER BY order_index DESC LIMIT 1", (cid,)).fetchone()["id"]

    token = get_csrf_token(client, f"/student/learn/{cid}")
    resp_on = client.post(
        f"/student/progress/toggle/{lid}",
        data={"csrf_token": token},
        headers={"X-Requested-With": "XMLHttpRequest"},
    )
    assert resp_on.status_code == 200
    assert resp_on.get_json()["completed"] is True
    assert resp_on.get_json()["progress_percent"] == 100.0

    resp_off = client.post(
        f"/student/progress/toggle/{lid}",
        data={"csrf_token": token},
        headers={"X-Requested-With": "XMLHttpRequest"},
    )
    assert resp_off.get_json()["completed"] is False
    assert resp_off.get_json()["progress_percent"] < 100.0
