from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_unenrolled_student_cannot_review_course(app, client):
    login_as(client, "ethan@edusmart.edu", "Student@123")
    with app.app_context():
        cid = get_db().execute("SELECT id FROM courses WHERE slug = 'python-foundations'").fetchone()["id"]
    token = get_csrf_token(client, f"/courses/{cid}")
    resp = client.post(
        f"/courses/{cid}/review",
        data={"csrf_token": token, "rating": "5", "comment": "Should not be allowed without enrollment."},
        follow_redirects=True,
    )
    assert "must be enrolled" in resp.get_data(as_text=True).lower()
