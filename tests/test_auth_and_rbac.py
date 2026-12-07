from tests.conftest import get_csrf_token, login_as


def test_landing_and_catalog_render_real_data(client):
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "EduSmart" in body
    assert "Popular Courses" in body

    cat_resp = client.get("/courses?q=Python")
    assert cat_resp.status_code == 200
    assert "Python Foundations" in cat_resp.get_data(as_text=True)


def test_student_registration_login_and_logout(client):
    token = get_csrf_token(client, "/auth/register")
    resp = client.post(
        "/auth/register",
        data={
            "csrf_token": token,
            "full_name": "Test Learner",
            "email": "testlearner@edusmart.edu",
            "password": "Password123",
            "confirm_password": "Password123",
            "role": "student",
            "interests": "python, flask",
            "preferred_categories": ["Python Programming"],
            "learning_goal": "Master Flask",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert "Welcome back, Test" in resp.get_data(as_text=True)

    # Logout
    token = get_csrf_token(client, "/student/dashboard")
    out_resp = client.post("/auth/logout", data={"csrf_token": token}, follow_redirects=True)
    assert out_resp.status_code == 200
    assert "signed out" in out_resp.get_data(as_text=True).lower()

    # Re-login
    login_resp = login_as(client, "testlearner@edusmart.edu", "Password123")
    assert login_resp.status_code == 200
    assert "Welcome back, Test" in login_resp.get_data(as_text=True)


def test_role_based_access_control(client):
    # Unauthenticated redirect
    resp = client.get("/student/dashboard", follow_redirects=False)
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]

    # Student cannot access teacher or admin routes
    login_as(client, "aarav@edusmart.edu", "Student@123")
    assert client.get("/teacher/dashboard").status_code == 403
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/student/dashboard").status_code == 200

    # Logout & login as teacher: cannot access admin
    token = get_csrf_token(client, "/student/dashboard")
    client.post("/auth/logout", data={"csrf_token": token})
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    assert client.get("/teacher/dashboard").status_code == 200
    assert client.get("/admin/dashboard").status_code == 403
    assert client.get("/student/dashboard").status_code == 403
