from tests.conftest import get_csrf_token, login_as


def test_notifications_mark_all_read_and_api(client):
    login_as(client, "aarav@edusmart.edu", "Student@123")
    before = client.get("/notifications/api/unread-count").get_json()["unread_count"]
    assert before >= 1

    token = get_csrf_token(client, "/notifications/")
    client.post("/notifications/read-all", data={"csrf_token": token}, follow_redirects=True)
    after = client.get("/notifications/api/unread-count").get_json()["unread_count"]
    assert after == 0
