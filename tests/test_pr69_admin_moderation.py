from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_admin_categories_and_moderation_toggle(app, client):
    login_as(client, "admin@edusmart.edu", "Admin@123")
    token = get_csrf_token(client, "/admin/categories")
    dup = client.post(
        "/admin/categories",
        data={"csrf_token": token, "name": "Cybersecurity", "description": "Dup", "icon": "bi-shield"},
        follow_redirects=True,
    )
    assert "already exists" in dup.get_data(as_text=True).lower()

    with app.app_context():
        did = get_db().execute("SELECT id FROM discussions LIMIT 1").fetchone()["id"]
    client.post(f"/admin/moderation/discussion/{did}/toggle", data={"csrf_token": token}, follow_redirects=True)
    with app.app_context():
        assert get_db().execute("SELECT is_visible FROM discussions WHERE id = ?", (did,)).fetchone()["is_visible"] == 0
