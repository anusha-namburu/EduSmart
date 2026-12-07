import io
from app.database import get_db
from app.services.recommender import recommend_courses_for_student
from tests.conftest import get_csrf_token, login_as


def test_ai_recommendations_consider_profile_and_history(app):
    with app.app_context():
        db = get_db()
        aarav = db.execute("SELECT id FROM users WHERE email = 'aarav@edusmart.edu'").fetchone()
        recs = recommend_courses_for_student(aarav["id"], limit=4)

        assert len(recs) > 0
        # Aarav already enrolled in Python Foundations & Applied Data Science; they must not appear
        enrolled_rows = db.execute("SELECT course_id FROM enrollments WHERE student_id = ?", (aarav["id"],)).fetchall()
        enrolled_ids = {r["course_id"] for r in enrolled_rows}
        for r in recs:
            assert r["id"] not in enrolled_ids
            assert len(r["recommendation_reasons"]) >= 1
            assert 35 <= r["recommendation_score"] <= 99

        # Machine Learning Systems (Data Science & AI, Advanced) should rank highly for Aarav
        top_titles = [r["title"] for r in recs[:2]]
        assert "Machine Learning Systems & Evaluation" in top_titles


def test_csrf_and_file_upload_security(app, client):
    # Missing CSRF token on POST must return 403
    resp = client.post(
        "/auth/login",
        data={"email": "aarav@edusmart.edu", "password": "Student@123"},
    )
    assert resp.status_code == 403

    # Teacher uploading disallowed .exe material must be rejected
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    with app.app_context():
        course = get_db().execute(
            "SELECT id FROM courses WHERE slug = 'python-foundations'"
        ).fetchone()
        course_id = course["id"]

    token = get_csrf_token(client, f"/teacher/courses/{course_id}/manage")
    bad_upload = client.post(
        f"/teacher/courses/{course_id}/materials/upload",
        data={
            "csrf_token": token,
            "title": "Malicious Executable",
            "material_file": (io.BytesIO(b"MZ..."), "payload.exe"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert bad_upload.status_code == 200
    assert "Invalid file type" in bad_upload.get_data(as_text=True)


def test_admin_analytics_pdf_report(client):
    login_as(client, "admin@edusmart.edu", "Admin@123")
    resp = client.get("/admin/reports/download")
    assert resp.status_code == 200
    assert resp.headers["Content-Type"] == "application/pdf"
    assert resp.data[:4] == b"%PDF"


def test_all_role_dashboards_and_subpages_render_cleanly(client):
    # Student views
    login_as(client, "aarav@edusmart.edu", "Student@123")
    for path in [
        "/student/dashboard",
        "/student/courses",
        "/student/certificates",
        "/quiz/history",
        "/notifications/",
        "/auth/profile",
    ]:
        assert client.get(path).status_code == 200, f"Student route failed: {path}"
    token = get_csrf_token(client, "/student/dashboard")
    client.post("/auth/logout", data={"csrf_token": token})

    # Teacher views
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    for path in [
        "/teacher/dashboard",
        "/teacher/courses",
        "/teacher/courses/new",
        "/teacher/courses/1/manage",
        "/teacher/quizzes/1/questions",
        "/teacher/students",
    ]:
        assert client.get(path).status_code == 200, f"Teacher route failed: {path}"
    token = get_csrf_token(client, "/teacher/dashboard")
    client.post("/auth/logout", data={"csrf_token": token})

    # Admin views
    login_as(client, "admin@edusmart.edu", "Admin@123")
    for path in [
        "/admin/dashboard",
        "/admin/users",
        "/admin/courses",
        "/admin/categories",
        "/admin/enrollments",
        "/admin/moderation",
        "/admin/analytics",
    ]:
        assert client.get(path).status_code == 200, f"Admin route failed: {path}"
