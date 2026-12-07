import os
import re
import secrets
import uuid
from functools import wraps
from flask import abort, current_app, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

from app.database import get_db


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-SHA256."""
    return generate_password_hash(password, method="pbkdf2:sha256", salt_length=16)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against a stored hash."""
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def generate_csrf_token() -> str:
    """Generate or retrieve a per-session CSRF token."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


def validate_csrf() -> bool:
    """Validate CSRF token on unsafe HTTP methods."""
    if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
        return True
    if not current_app.config.get("WTF_CSRF_ENABLED", True):
        return True
    session_token = session.get("_csrf_token")
    submitted_token = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
    if not session_token or not submitted_token:
        return False
    return secrets.compare_digest(str(session_token), str(submitted_token))


def load_current_user():
    """Load the currently authenticated active user into flask.g."""
    user_id = session.get("user_id")
    if not user_id:
        g.current_user = None
        return None
    db = get_db()
    user = db.execute(
        "SELECT id, full_name, email, role, bio, interests, preferred_categories, "
        "learning_goal, avatar_color, is_active, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    if user is None or not user["is_active"]:
        session.clear()
        g.current_user = None
        return None
    g.current_user = user
    return user


def login_required(view):
    """Require an authenticated user for a route."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.current_user is None:
            flash("Please sign in to access that page.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    """Require the authenticated user to hold one of the specified roles."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.current_user is None:
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login", next=request.path))
            if g.current_user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def validate_email(email: str) -> bool:
    """Validate basic email format."""
    if not email or len(email) > 180:
        return False
    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
    return bool(re.match(pattern, email.strip()))


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Validate minimum password complexity."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return False, "Password must include at least one letter and one number."
    return True, ""


def allowed_file(filename: str, allowed_extensions: set[str]) -> bool:
    """Check if filename has an allowed extension."""
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_extensions


def save_uploaded_file(file_storage, subfolder: str, allowed_extensions: set[str]) -> tuple[str | None, int, str | None]:
    """
    Validate and securely save an uploaded file inside static/uploads/<subfolder>.
    Returns (relative_static_path, size_kb, error_message).
    """
    if not file_storage or not file_storage.filename:
        return None, 0, "No file selected."

    original = secure_filename(file_storage.filename)
    if not allowed_file(original, allowed_extensions):
        allowed_str = ", ".join(sorted(allowed_extensions))
        return None, 0, f"Invalid file type. Allowed extensions: {allowed_str}."

    ext = original.rsplit(".", 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    target_dir = os.path.join(current_app.config["UPLOAD_FOLDER"], subfolder)
    os.makedirs(target_dir, exist_ok=True)
    full_path = os.path.join(target_dir, unique_name)

    file_storage.save(full_path)
    size_bytes = os.path.getsize(full_path)
    max_bytes = current_app.config.get("MAX_CONTENT_LENGTH", 16 * 1024 * 1024)
    if size_bytes <= 0:
        os.remove(full_path)
        return None, 0, "Uploaded file is empty."
    if size_bytes > max_bytes:
        os.remove(full_path)
        return None, 0, "Uploaded file exceeds maximum allowed size."

    size_kb = max(1, (size_bytes + 1023) // 1024)
    rel_path = f"uploads/{subfolder}/{unique_name}"
    return rel_path, size_kb, None
