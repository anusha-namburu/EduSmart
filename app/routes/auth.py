from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from app.database import get_db
from app.security import (
    hash_password,
    login_required,
    validate_email,
    validate_password_strength,
    verify_password,
)
from app.utils import create_notification, log_activity

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _redirect_for_role(role: str):
    if role == "admin":
        return redirect(url_for("admin.dashboard"))
    if role == "teacher":
        return redirect(url_for("teacher.dashboard"))
    return redirect(url_for("student.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate student, teacher, or administrator."""
    if g.current_user is not None:
        return _redirect_for_role(g.current_user["role"])

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        next_url = request.args.get("next") or request.form.get("next") or ""

        db = get_db()
        user = db.execute("SELECT * FROM users WHERE LOWER(email) = ?", (email,)).fetchone()
        if not user or not verify_password(user["password_hash"], password):
            flash("Invalid email address or password.", "danger")
            return render_template("auth/login.html", email=email)

        if not user["is_active"]:
            flash("Your account has been deactivated. Contact an administrator.", "danger")
            return render_template("auth/login.html", email=email)

        # Preserve CSRF token across session rotation
        csrf_tok = session.get("_csrf_token")
        session.clear()
        if csrf_tok:
            session["_csrf_token"] = csrf_tok
        session["user_id"] = user["id"]
        session["user_role"] = user["role"]
        session.permanent = True

        log_activity(user["id"], "login", f"{user['role'].title()} signed in")
        db.commit()
        flash(f"Welcome back, {user['full_name']}!", "success")

        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return _redirect_for_role(user["role"])

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new student or teacher account."""
    if g.current_user is not None:
        return _redirect_for_role(g.current_user["role"])

    db = get_db()
    categories = db.execute("SELECT name FROM categories ORDER BY name").fetchall()

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        role = (request.form.get("role") or "student").strip().lower()
        interests = (request.form.get("interests") or "").strip()
        selected_cats = request.form.getlist("preferred_categories")
        preferred_categories = ",".join(c.strip() for c in selected_cats if c.strip())
        learning_goal = (request.form.get("learning_goal") or "").strip()

        if role not in ("student", "teacher"):
            flash("Invalid registration role selected.", "danger")
            return render_template("auth/register.html", categories=categories)

        if len(full_name) < 2:
            flash("Full name must be at least 2 characters.", "danger")
            return render_template("auth/register.html", categories=categories)

        if not validate_email(email):
            flash("Please enter a valid email address.", "danger")
            return render_template("auth/register.html", categories=categories)

        ok, msg = validate_password_strength(password)
        if not ok:
            flash(msg, "danger")
            return render_template("auth/register.html", categories=categories)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html", categories=categories)

        existing = db.execute("SELECT id FROM users WHERE LOWER(email) = ?", (email,)).fetchone()
        if existing:
            flash("An account with this email already exists.", "danger")
            return render_template("auth/register.html", categories=categories)

        avatar_color = "#2563eb" if role == "student" else "#6366f1"
        cur = db.execute(
            """
            INSERT INTO users (
                full_name, email, password_hash, role, interests,
                preferred_categories, learning_goal, avatar_color
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                full_name,
                email,
                hash_password(password),
                role,
                interests,
                preferred_categories,
                learning_goal,
                avatar_color,
            ),
        )
        new_id = cur.lastrowid
        create_notification(
            new_id,
            "Welcome to EduSmart!",
            "Your account is active. Explore courses tailored to your goals.",
            category="success",
            link=f"/{role}/dashboard",
        )
        log_activity(new_id, "register", f"Registered new {role} account: {email}")
        db.commit()

        session["user_id"] = new_id
        session["user_role"] = role
        session.permanent = True
        flash("Account created successfully! Welcome to EduSmart.", "success")
        return _redirect_for_role(role)

    return render_template("auth/register.html", categories=categories)


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Sign out the current user safely."""
    uid = g.current_user["id"]
    db = get_db()
    log_activity(uid, "logout", "User signed out")
    db.commit()
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """View and update user profile, learning preferences, and password."""
    db = get_db()
    categories = db.execute("SELECT name FROM categories ORDER BY name").fetchall()

    if request.method == "POST":
        action = request.form.get("action") or "update_profile"

        if action == "change_password":
            current_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""

            user_row = db.execute(
                "SELECT password_hash FROM users WHERE id = ?", (g.current_user["id"],)
            ).fetchone()
            if not verify_password(user_row["password_hash"], current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("auth.profile"))

            ok, msg = validate_password_strength(new_pw)
            if not ok:
                flash(msg, "danger")
                return redirect(url_for("auth.profile"))

            if new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("auth.profile"))

            db.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (hash_password(new_pw), g.current_user["id"]),
            )
            log_activity(g.current_user["id"], "password_changed", "Updated account password")
            db.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("auth.profile"))

        full_name = (request.form.get("full_name") or "").strip()
        bio = (request.form.get("bio") or "").strip()
        interests = (request.form.get("interests") or "").strip()
        learning_goal = (request.form.get("learning_goal") or "").strip()
        avatar_color = (request.form.get("avatar_color") or "#2563eb").strip()
        selected_cats = request.form.getlist("preferred_categories")
        preferred_categories = ",".join(c.strip() for c in selected_cats if c.strip())

        if len(full_name) < 2:
            flash("Full name must be at least 2 characters.", "danger")
            return redirect(url_for("auth.profile"))

        db.execute(
            """
            UPDATE users
            SET full_name = ?, bio = ?, interests = ?, preferred_categories = ?,
                learning_goal = ?, avatar_color = ?
            WHERE id = ?
            """,
            (
                full_name,
                bio,
                interests,
                preferred_categories,
                learning_goal,
                avatar_color,
                g.current_user["id"],
            ),
        )
        log_activity(g.current_user["id"], "profile_updated", "Updated profile & learning preferences")
        db.commit()
        flash("Profile settings updated.", "success")
        return redirect(url_for("auth.profile"))

    selected_cat_list = [
        c.strip() for c in (g.current_user["preferred_categories"] or "").split(",") if c.strip()
    ]
    return render_template(
        "auth/profile.html",
        categories=categories,
        selected_cat_list=selected_cat_list,
    )
