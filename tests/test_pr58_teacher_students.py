from tests.conftest import login_as


def test_teacher_students_view_lists_enrolled_learners(client):
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    resp = client.get("/teacher/students")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Aarav Sharma" in html
    assert "Python Foundations" in html
