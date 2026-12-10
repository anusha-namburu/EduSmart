import os
import click
from flask import Flask, abort, g, render_template

from config import config_map
from app.database import init_app as init_db_app, init_db
from app.security import generate_csrf_token, load_current_user, validate_csrf
from app.seed import seed_database
from app.utils import get_unread_notification_count


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    """Application factory for EduSmart."""
    app = Flask(__name__, instance_relative_config=True)

    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    cfg_class = config_map.get(env_name, config_map["development"])
    app.config.from_object(cfg_class)

    if config_overrides:
        app.config.update(config_overrides)

    os.makedirs(app.instance_path, exist_ok=True)
    for sub in ("thumbnails", "materials", "videos", "certificates"):
        os.makedirs(os.path.join(app.config["UPLOAD_FOLDER"], sub), exist_ok=True)

    init_db_app(app)

    @app.before_request
    def _security_hooks():
        if not validate_csrf():
            abort(403, description="Invalid or missing CSRF token.")
        load_current_user()

    @app.after_request
    def _apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.context_processor
    def _inject_globals():
        unread = 0
        if getattr(g, "current_user", None):
            unread = get_unread_notification_count(g.current_user["id"])
        return {
            "csrf_token": generate_csrf_token,
            "current_user": getattr(g, "current_user", None),
            "unread_notifications": unread,
        }

    # Register modular blueprints
    from app.routes.main import main_bp
    from app.routes.auth import auth_bp
    from app.routes.student import student_bp
    from app.routes.teacher import teacher_bp
    from app.routes.admin import admin_bp
    from app.routes.quiz import quiz_bp
    from app.routes.discussion import discussion_bp
    from app.routes.notification import notification_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(teacher_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(quiz_bp)
    app.register_blueprint(discussion_bp)
    app.register_blueprint(notification_bp)

    # Error handlers
    @app.errorhandler(403)
    def forbidden(e):
        return render_template("errors/403.html", error=e), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template("errors/404.html", error=e), 404

    @app.errorhandler(413)
    def file_too_large(e):
        return render_template("errors/403.html", error="Uploaded file exceeds maximum allowed size (16MB)."), 413

    @app.errorhandler(500)
    def server_error(e):
        return render_template("errors/500.html", error=e), 500

    # CLI Commands
    @app.cli.command("init-db")
    def init_db_command():
        init_db()
        click.echo("Initialized the EduSmart SQLite database.")

    @app.cli.command("seed-db")
    def seed_db_command():
        seeded = seed_database(app)
        if seeded:
            click.echo("Seeded EduSmart database with sample users, courses, quizzes, and analytics data.")
        else:
            click.echo("Database already contains data; skipping seed.")

    # Auto-initialize & seed on first non-testing startup
    if not app.config.get("TESTING", False):
        with app.app_context():
            init_db()
            seed_database(app)

    return app
