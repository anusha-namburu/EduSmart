# EduSmart Transparent AI Recommendation Engine

Implemented in `app/services/recommender.py`, recommendations score non-enrolled approved courses across 5 signals:

1. **Preferred Categories (up to 25 pts):** Exact match with user's selected categories.
2. **Interests & Goals (up to 25 pts):** Keyword token overlap with course metadata.
3. **Enrollment & Lesson History (up to 25 pts):** Category momentum and next-level progression (`Beginner -> Intermediate -> Advanced`).
4. **Quiz Performance Readiness (up to 15 pts):** Adapts difficulty level based on average submitted quiz score.
5. **Course Ratings & Popularity (up to 10 pts):** Community review validation.
