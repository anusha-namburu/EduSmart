from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_admin_course_filter_and_reject(app, client):
    login_as(client, "admin@edusmart.edu", "Admin@123")
    pend_resp = client.get("/admin/courses?status=pending")
    assert pend_resp.status_code == 200
    assert "Zero-Trust Cloud Security" in pend_resp.get_data(as_text=True)

    with app.app_context():
        cid = get_db().execute("SELECT id FROM courses WHERE status = 'pending' LIMIT 1").fetchone()["id"]
    token = get_csrf_token(client, "/admin/courses")
    client.post(f"/admin/courses/{cid}/reject", data={"csrf_token": token, "reason": "Add quiz questions"}, follow_redirects=True)
    with app.app_context():
        row = get_db().execute("SELECT status, rejection_reason FROM courses WHERE id = ?", (cid,)).fetchone()
        assert row["status"] == "rejected"
        assert "Add quiz questions" in row["rejection_reason"]
