def test_unauthenticated_users_redirect_to_login(client):
    for path in [
        "/student/dashboard",
        "/teacher/dashboard",
        "/admin/dashboard",
        "/quiz/history",
        "/notifications/",
        "/auth/profile",
    ]:
        resp = client.get(path, follow_redirects=False)
        assert resp.status_code == 302
        assert "/auth/login" in resp.headers["Location"]
