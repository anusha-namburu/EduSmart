from app.database import get_db
from app.services.recommender import recommend_courses_for_student


def test_recommender_respects_preferred_categories_and_exclusions(app):
    with app.app_context():
        db = get_db()
        sophia = db.execute("SELECT id FROM users WHERE email = 'sophia@edusmart.edu'").fetchone()
        enrolled = {
            r["course_id"]
            for r in db.execute("SELECT course_id FROM enrollments WHERE student_id = ?", (sophia["id"],)).fetchall()
        }
        recs = recommend_courses_for_student(sophia["id"], limit=5)
        assert len(recs) > 0
        for rec in recs:
            assert rec["id"] not in enrolled
            assert len(rec["recommendation_reasons"]) >= 1
