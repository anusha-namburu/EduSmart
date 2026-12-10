from tests.conftest import get_csrf_token


def test_login_rejects_bad_password_and_blocks_open_redirect(client):
    token = get_csrf_token(client, "/auth/login")
    bad = client.post(
        "/auth/login",
        data={"csrf_token": token, "email": "aarav@edusmart.edu", "password": "WrongPassword9"},
        follow_redirects=True,
    )
    assert "Invalid email address or password" in bad.get_data(as_text=True)

    good = client.post(
        "/auth/login?next=//evil.example.com",
        data={"csrf_token": token, "email": "aarav@edusmart.edu", "password": "Student@123"},
        follow_redirects=False,
    )
    assert good.status_code == 302
    assert "evil.example.com" not in good.headers["Location"]
