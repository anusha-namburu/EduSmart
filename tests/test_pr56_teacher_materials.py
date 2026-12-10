import io
from app.database import get_db
from tests.conftest import get_csrf_token, login_as


def test_teacher_upload_and_delete_material(app, client):
    login_as(client, "marcus.vance@edusmart.edu", "Teacher@123")
    with app.app_context():
        cid = get_db().execute("SELECT id FROM courses WHERE slug = 'python-foundations'").fetchone()["id"]
    token = get_csrf_token(client, f"/teacher/courses/{cid}/manage")

    up_resp = client.post(
        f"/teacher/courses/{cid}/materials/upload",
        data={
            "csrf_token": token,
            "title": "Quick Cheat Sheet",
            "description": "Syntax summary",
            "material_file": (io.BytesIO(b"List comprehension notes"), "cheatsheet.txt"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert "Study material uploaded successfully" in up_resp.get_data(as_text=True)

    with app.app_context():
        mid = get_db().execute("SELECT id FROM materials WHERE title = 'Quick Cheat Sheet'").fetchone()["id"]
    del_resp = client.post(f"/teacher/materials/{mid}/delete", data={"csrf_token": token}, follow_redirects=True)
    assert "Study material deleted" in del_resp.get_data(as_text=True)
