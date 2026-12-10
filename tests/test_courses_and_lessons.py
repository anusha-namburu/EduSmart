from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_teacher_course_creation_and_admin_approval(app, client):
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    token = get_csrf_token(client, "/teacher/courses/new")

    with app.app_context():
        cat_id = get_db().execute("SELECT id FROM categories LIMIT 1").fetchone()["id"]

    resp = client.post(
        "/teacher/courses/new",
        data={
            "csrf_token": token,
            "title": "Advanced SQLite Internals",
            "category_id": str(cat_id),
            "level": "Advanced",
            "duration_hours": "8.5",
            "short_description": "Deep dive into B-trees, WAL mode, and query optimization.",
            "description": "Comprehensive engineering course on relational internals and SQLite performance.",
            "tags": "sqlite, database, performance",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Advanced SQLite Internals" in resp.get_data(as_text=True)

    with app.app_context():
        course = get_db().execute(
            "SELECT * FROM courses WHERE title = 'Advanced SQLite Internals'"
        ).fetchone()
        assert course is not None
        assert course["status"] == "pending"
        course_id = course["id"]

    # Logout teacher, login admin, approve course
    token = get_csrf_token(client, "/teacher/dashboard")
    client.post("/auth/logout", data={"csrf_token": token})
    login_as(client, "admin@edusmart.edu", "Admin@123")

    token = get_csrf_token(client, "/admin/courses")
    app_resp = client.post(
        f"/admin/courses/{course_id}/approve",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert app_resp.status_code == 200
    with app.app_context():
        updated = get_db().execute("SELECT status FROM courses WHERE id = ?", (course_id,)).fetchone()
        assert updated["status"] == "approved"


def test_student_enrollment_and_lesson_access(app, client):
    login_as(client, "ethan@edusmart.edu", "Student@123")

    with app.app_context():
        course = get_db().execute(
            "SELECT id FROM courses WHERE slug = 'python-foundations'"
        ).fetchone()
        course_id = course["id"]

    # Before enrollment, accessing /student/learn redirects with warning
    before_resp = client.get(f"/student/learn/{course_id}", follow_redirects=False)
    assert before_resp.status_code == 302

    # Enroll
    token = get_csrf_token(client, f"/courses/{course_id}")
    enroll_resp = client.post(
        f"/student/enroll/{course_id}",
        data={"csrf_token": token},
        follow_redirects=True,
    )
    assert enroll_resp.status_code == 200
    assert "Python Foundations" in enroll_resp.get_data(as_text=True)

    # Lesson access succeeds now
    learn_resp = client.get(f"/student/learn/{course_id}")
    assert learn_resp.status_code == 200
    assert "Module 1" in learn_resp.get_data(as_text=True)

    # Enrolled student can download study material PDF
    with app.app_context():
        mat = get_db().execute("SELECT id FROM materials WHERE course_id = ?", (course_id,)).fetchone()
        mat_id = mat["id"]
    mat_resp = client.get(f"/student/materials/{mat_id}/download")
    assert mat_resp.status_code == 200
    assert mat_resp.data[:4] == b"%PDF"

    # Enrolled student can post in course discussions
    token = get_csrf_token(client, f"/courses/{course_id}")
    disc_resp = client.post(
        f"/discussions/post/{course_id}",
        data={
            "csrf_token": token,
            "title": "Question on list comprehensions",
            "content": "When should we prefer generator expressions over list comprehensions?",
        },
        follow_redirects=True,
    )
    assert disc_resp.status_code == 200
    assert "Question on list comprehensions" in disc_resp.get_data(as_text=True)

def test_catalog_pagination_and_filters(client):
    p1 = client.get("/courses?page=1")
    p2 = client.get("/courses?page=2")
    assert p1.status_code == 200
    assert p2.status_code == 200
    assert "9 Courses Found" in p1.get_data(as_text=True)

    filtered = client.get("/courses?level=Advanced&sort=rating")
    assert filtered.status_code == 200
    assert "Machine Learning Systems" in filtered.get_data(as_text=True)

def test_course_search_api_json(client):
    resp = client.get("/api/courses/search?q=flask")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["count"] >= 1
    titles = [c["title"] for c in data["courses"]]
    assert any("Flask" in t for t in titles)
    assert all("Zero-Trust" not in t for t in titles)
