import os
import pytest

from app import create_app
from app.database import init_db
from app.seed import seed_database


@pytest.fixture
def app(tmp_path):
    """Create an isolated Flask app instance with a temporary SQLite database and upload directory."""
    db_path = str(tmp_path / "test_edusmart.db")
    upload_dir = str(tmp_path / "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    app = create_app(
        "testing",
        config_overrides={
            "DATABASE_PATH": db_path,
            "UPLOAD_FOLDER": upload_dir,
            "SECRET_KEY": "test-secret-key",
            "WTF_CSRF_ENABLED": True,
        },
    )

    with app.app_context():
        init_db()
        seed_database(app)

    yield app


@pytest.fixture
def client(app):
    return app.test_client()


def get_csrf_token(client, url="/auth/login"):
    """Fetch a page and extract the CSRF token from the rendered meta tag."""
    resp = client.get(url)
    html = resp.get_data(as_text=True)
    marker = 'name="csrf-token" content="'
    start = html.find(marker)
    if start == -1:
        return ""
    start += len(marker)
    end = html.find('"', start)
    return html[start:end]


def login_as(client, email: str, password: str):
    """Helper to sign in via POST /auth/login with valid CSRF token."""
    token = get_csrf_token(client, "/auth/login")
    return client.post(
        "/auth/login",
        data={"csrf_token": token, "email": email, "password": password},
        follow_redirects=True,
    )
