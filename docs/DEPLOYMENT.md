# EduSmart Deployment Checklist

1. Set `FLASK_ENV=production` and a strong `SECRET_KEY` in `.env`.
2. Serve behind HTTPS and set `SESSION_COOKIE_SECURE=true`.
3. Launch with Gunicorn (`gunicorn -c gunicorn.conf.py run:app`) or Waitress.
4. Schedule regular backups of `instance/edusmart.db` and `app/static/uploads/`.
5. Rotate or remove demo accounts before exposing publicly.
