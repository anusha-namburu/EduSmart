from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_admin_user_management_and_self_guard(app, client):
    login_as(client, "admin@edusmart.edu", "Admin@123")
    with app.app_context():
        db = get_db()
        admin_id = db.execute("SELECT id FROM users WHERE email = 'admin@edusmart.edu'").fetchone()["id"]
        student_id = db.execute("SELECT id FROM users WHERE email = 'priya@edusmart.edu'").fetchone()["id"]

    token = get_csrf_token(client, "/admin/users")
    self_resp = client.post(f"/admin/users/{admin_id}/toggle-active", data={"csrf_token": token}, follow_redirects=True)
    assert "cannot deactivate your own" in self_resp.get_data(as_text=True).lower()

    client.post(f"/admin/users/{student_id}/toggle-active", data={"csrf_token": token}, follow_redirects=True)
    with app.app_context():
        assert get_db().execute("SELECT is_active FROM users WHERE id = ?", (student_id,)).fetchone()["is_active"] == 0
