# EduSmart Route & Endpoint Reference

| Route | Method | Access | Purpose |
| :--- | :---: | :--- | :--- |
| `/` | GET | Public | Landing page with real DB statistics & popular courses |
| `/courses` | GET | Public | Searchable, filterable, paginated course catalog |
| `/api/courses/search` | GET | Public | JSON search over approved courses |
| `/health` | GET | Public | Application & SQLite health JSON |
| `/student/dashboard` | GET | Student | KPIs, Chart.js progress/quiz charts, AI recommendations |
| `/student/certificates/<id>/download` | GET | Student | ReportLab PDF certificate download |
| `/teacher/dashboard` | GET | Teacher | Course metrics & student discussions |
| `/admin/reports/download` | GET | Admin | ReportLab PDF platform analytics report |
