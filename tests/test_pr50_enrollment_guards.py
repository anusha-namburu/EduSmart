from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_duplicate_enrollment_and_pending_course_guard(app, client):
    login_as(client, "ethan@edusmart.edu", "Student@123")
    with app.app_context():
        db = get_db()
        approved_id = db.execute("SELECT id FROM courses WHERE slug = 'python-foundations'").fetchone()["id"]
        pending_id = db.execute("SELECT id FROM courses WHERE status = 'pending' LIMIT 1").fetchone()["id"]

    token = get_csrf_token(client, f"/courses/{approved_id}")
    client.post(f"/student/enroll/{approved_id}", data={"csrf_token": token}, follow_redirects=True)
    dup = client.post(f"/student/enroll/{approved_id}", data={"csrf_token": token}, follow_redirects=True)
    assert "already enrolled" in dup.get_data(as_text=True).lower()

    assert client.post(f"/student/enroll/{pending_id}", data={"csrf_token": token}).status_code == 404
