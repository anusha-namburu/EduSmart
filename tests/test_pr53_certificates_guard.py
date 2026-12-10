from app.database import get_db
from tests.conftest import login_as


def test_certificate_download_blocked_when_incomplete(app, client):
    login_as(client, "aarav@edusmart.edu", "Student@123")
    with app.app_context():
        cid = get_db().execute("SELECT id FROM courses WHERE slug = 'applied-data-science-python'").fetchone()["id"]
    resp = client.get(f"/student/certificates/{cid}/download", follow_redirects=True)
    assert resp.status_code == 200
    assert "complete 100%" in resp.get_data(as_text=True).lower()
