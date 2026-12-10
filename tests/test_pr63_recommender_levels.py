from app.database import get_db
from app.services.recommender import recommend_courses_for_student


def test_recommender_adapts_difficulty_to_quiz_average(app):
    with app.app_context():
        db = get_db()
        lucas = db.execute("SELECT id FROM users WHERE email = 'lucas@edusmart.edu'").fetchone()
        recs = recommend_courses_for_student(lucas["id"], limit=6)
        assert any(
            "Foundational" in " ".join(r["recommendation_reasons"]) or r["level"] == "Beginner"
            for r in recs
        )
