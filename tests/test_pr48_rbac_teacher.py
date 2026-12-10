from app.database import get_db
from tests.conftest import login_as


def test_teacher_blocked_from_admin_student_and_other_teacher_courses(app, client):
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    for path in ["/admin/dashboard", "/admin/users", "/student/dashboard", "/student/courses"]:
        assert client.get(path).status_code == 403

    with app.app_context():
        other_id = get_db().execute(
            "SELECT c.id FROM courses c JOIN users u ON u.id = c.teacher_id WHERE u.email = 'elena.rostova@edusmart.edu' LIMIT 1"
        ).fetchone()["id"]
    assert client.get(f"/teacher/courses/{other_id}/manage").status_code == 403
