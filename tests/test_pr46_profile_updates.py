from tests.conftest import get_csrf_token, login_as


def test_profile_update_and_password_rotation(client):
    login_as(client, "maya@edusmart.edu", "Student@123")
    token = get_csrf_token(client, "/auth/profile")
    resp = client.post(
        "/auth/profile",
        data={
            "csrf_token": token,
            "action": "update_profile",
            "full_name": "Maya Patel",
            "bio": "Data Analyst",
            "interests": "sql, python, analytics",
            "preferred_categories": ["Data Science & AI"],
            "learning_goal": "Lead BI Analytics",
            "avatar_color": "#4f46e5",
        },
        follow_redirects=True,
    )
    assert "Profile settings updated" in resp.get_data(as_text=True)

    pw = client.post(
        "/auth/profile",
        data={
            "csrf_token": token,
            "action": "change_password",
            "current_password": "Student@123",
            "new_password": "MayaNewPass99",
            "confirm_password": "MayaNewPass99",
        },
        follow_redirects=True,
    )
    assert "Password updated successfully" in pw.get_data(as_text=True)
