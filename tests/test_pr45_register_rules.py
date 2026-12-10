from tests.conftest import get_csrf_token


def test_registration_blocks_admin_role_and_mismatched_passwords(client):
    token = get_csrf_token(client, "/auth/register")
    admin_attempt = client.post(
        "/auth/register",
        data={
            "csrf_token": token,
            "full_name": "Fake Admin",
            "email": "fakeadmin@edusmart.edu",
            "password": "Password123",
            "confirm_password": "Password123",
            "role": "admin",
        },
        follow_redirects=True,
    )
    assert "Invalid registration role" in admin_attempt.get_data(as_text=True)

    mismatch = client.post(
        "/auth/register",
        data={
            "csrf_token": token,
            "full_name": "Mismatch User",
            "email": "mismatch@edusmart.edu",
            "password": "Password123",
            "confirm_password": "Password456",
            "role": "student",
        },
        follow_redirects=True,
    )
    assert "do not match" in mismatch.get_data(as_text=True).lower()
