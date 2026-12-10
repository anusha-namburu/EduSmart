from app.database import get_db
from tests.conftest import login_as


def test_material_download_requires_enrollment(app, client):
    with app.app_context():
        mat = get_db().execute(
            "SELECT m.id FROM materials m JOIN courses c ON c.id = m.course_id WHERE c.slug = 'python-foundations' LIMIT 1"
        ).fetchone()
    login_as(client, "ethan@edusmart.edu", "Student@123")
    assert client.get(f"/student/materials/{mat['id']}/download").status_code == 403

    login_as(client, "admin@edusmart.edu", "Admin@123")
    # Log out ethan first
    assert client.get("/student/materials/999999/download").status_code in (403, 404)
