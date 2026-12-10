from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_teacher_can_edit_own_course(app, client):
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    with app.app_context():
        cid = get_db().execute("SELECT id, category_id FROM courses WHERE slug = 'python-foundations'").fetchone()
    token = get_csrf_token(client, f"/teacher/courses/{cid['id']}/edit")
    resp = client.post(
        f"/teacher/courses/{cid['id']}/edit",
        data={
            "csrf_token": token,
            "title": "Python Foundations Revised",
            "category_id": str(cid["category_id"]),
            "level": "Beginner",
            "duration_hours": "9.0",
            "short_description": "Updated foundational Python course summary.",
            "description": "Updated full description for Python Foundations.",
            "tags": "python, basics",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Python Foundations Revised" in resp.get_data(as_text=True)
