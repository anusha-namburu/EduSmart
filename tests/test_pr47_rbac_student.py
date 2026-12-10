from tests.conftest import login_as


def test_student_blocked_from_teacher_and_admin_routes(client):
    login_as(client, "aarav@edusmart.edu", "Student@123")
    for path in [
        "/teacher/dashboard",
        "/teacher/courses",
        "/teacher/courses/new",
        "/teacher/students",
        "/admin/dashboard",
        "/admin/users",
        "/admin/courses",
        "/admin/categories",
        "/admin/enrollments",
        "/admin/moderation",
        "/admin/analytics",
    ]:
        assert client.get(path).status_code == 403
